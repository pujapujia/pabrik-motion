"""Real drawing assets, downloaded once on the VPS (not stored in the repo):
- World map: Natural Earth admin-0 countries, 1:110m and 1:50m (public domain).
- Illustrations: Microsoft Fluent Emoji "Color" (shaded) and "Flat" SVGs (MIT licence), ~1,300 animals, objects, food, places, tools...
- Country flags: lipis/flag-icons (MIT licence), fetched per country on first use.
Run `python -m engine.aset` to download (pasang.sh does this); the code also downloads lazily on first use."""
import glob, json, os, pickle, re, subprocess, sys, threading, urllib.request
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "data", "aset")
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_{}_admin_0_countries.geojson"
FLUENT = "https://github.com/microsoft/fluentui-emoji"
FLAG = "https://raw.githubusercontent.com/lipis/flag-icons/main/flags/4x3/{}.svg"
_lock = threading.Lock()
_peta = {}
_emoji = None


# ---------------------------------------------------------------- download
def _unduh(url, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f: f.write(r.read())
    os.replace(tmp, dst)


def siapkan_peta():
    for skala in ("110m", "50m"):
        p = os.path.join(DIR, "peta", f"ne_{skala}.geojson")
        if not os.path.exists(p): print(f"unduh peta {skala}…"); _unduh(NE.format(skala), p)


SPARSE = ["/assets/*/Color/*.svg", "/assets/*/Default/Color/*.svg", "/assets/*/Flat/*.svg", "/assets/*/Default/Flat/*.svg", "/assets/*/metadata.json", "/LICENSE"]
VERSI_INDEKS = 2   # 2 = prefers the shaded "Color" style


def siapkan_emoji():
    d = os.path.join(DIR, "fluentui-emoji")
    if not os.path.isdir(os.path.join(d, "assets")):
        print("unduh ilustrasi Fluent Emoji…")
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--sparse", "--depth", "1", FLUENT, d], check=True)
        subprocess.run(["git", "-C", d, "sparse-checkout", "set", "--no-cone"] + SPARSE, check=True)
    elif not glob.glob(os.path.join(d, "assets", "Giraffe", "Color", "*.svg")):   # older install had Flat only
        print("tambah ilustrasi gaya Color…")
        subprocess.run(["git", "-C", d, "sparse-checkout", "set", "--no-cone"] + SPARSE, check=True)
    idx = os.path.join(d, "indeks.json")
    try: ok = json.load(open(idx, encoding="utf-8")).get("versi") == VERSI_INDEKS
    except Exception: ok = False
    if not ok: _buat_indeks(d, idx)


def _norm(s): return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _buat_indeks(d, out):
    nama, glyph, kata = {}, {}, {}
    for folder in sorted(os.listdir(os.path.join(d, "assets"))):
        fs = [f for st in ("Color", "Flat") for f in glob.glob(os.path.join(d, "assets", folder, st, "*.svg")) + glob.glob(os.path.join(d, "assets", folder, "Default", st, "*.svg"))]
        if not fs: continue
        rel = os.path.relpath(fs[0], d)
        try: m = json.load(open(os.path.join(d, "assets", folder, "metadata.json"), encoding="utf-8"))
        except Exception: m = {}
        for k in {_norm(folder), _norm(m.get("cldr")), _norm(m.get("tts"))}:
            if k: nama.setdefault(k, rel)
        if m.get("glyph"): glyph[m["glyph"].replace("️", "")] = rel
        if m.get("unicode"): glyph.setdefault(m["unicode"].split()[0].lower(), rel)
        for k in m.get("keywords", []): kata.setdefault(_norm(k), rel)
    json.dump({"versi": VERSI_INDEKS, "nama": nama, "glyph": glyph, "kata": kata}, open(out, "w"), ensure_ascii=False)


def siapkan():
    siapkan_peta(); siapkan_emoji()


# ---------------------------------------------------------------- emoji lookup
def cari_emoji(q):
    """emoji character, English name ('giraffe', 'world map') or keyword -> absolute svg path, or None"""
    global _emoji
    if not q: return None
    with _lock:
        if _emoji is None:
            try: siapkan_emoji(); _emoji = json.load(open(os.path.join(DIR, "fluentui-emoji", "indeks.json"), encoding="utf-8"))
            except Exception as e: print("aset emoji:", e); _emoji = {"nama": {}, "glyph": {}, "kata": {}}
    base = os.path.join(DIR, "fluentui-emoji")
    s = str(q).strip(); g = s.replace("️", "")
    rel = _emoji["glyph"].get(g) or _emoji["glyph"].get(g[:1])
    if not rel:
        k = _norm(s)
        rel = _emoji["nama"].get(k) or _emoji["kata"].get(k)
        if not rel and k:   # last resort: a name that contains all the words
            ws = k.split()
            rel = next((v for n, v in _emoji["nama"].items() if all(w in n.split() for w in ws)), None)
    return os.path.join(base, rel) if rel else None


# ---------------------------------------------------------------- map data
def _merc(lat): return np.degrees(np.log(np.tan(np.radians(45 + np.clip(lat, -84, 84) / 2))))


def peta(skala="110m"):
    """list of countries: {'nama': {...names lower}, 'iso2', 'id', 'poly': [array Nx2 (lon, merc-lat)], 'bbox', 'utama'} (cached)"""
    with _lock:
        if skala in _peta: return _peta[skala]
        pk = os.path.join(DIR, "peta", f"ne_{skala}.pkl")
        if os.path.exists(pk):
            _peta[skala] = pickle.load(open(pk, "rb")); return _peta[skala]
        siapkan_peta()
        gj = json.load(open(os.path.join(DIR, "peta", f"ne_{skala}.geojson"), encoding="utf-8"))
        out = []
        for f in gj["features"]:
            pr = f["properties"]; geom = f.get("geometry") or {}
            rings = geom.get("coordinates", [])
            polys = [rings[0]] if geom.get("type") == "Polygon" else [p[0] for p in rings] if geom.get("type") == "MultiPolygon" else []
            arr = []
            for ring in polys:
                a = np.asarray(ring, dtype=np.float32)
                if len(a) < 3: continue
                a[:, 1] = _merc(a[:, 1]); arr.append(a)
            if not arr: continue
            luas = [abs(np.sum(a[:-1, 0] * a[1:, 1] - a[1:, 0] * a[:-1, 1])) for a in arr]
            utama = arr[int(np.argmax(luas))]
            names = {_norm(pr.get(k)) for k in ("NAME", "NAME_ID", "NAME_EN", "NAME_LONG", "ADMIN", "SOVEREIGNT", "ISO_A2", "ISO_A3", "NAME_ALT") if pr.get(k)}
            allp = np.concatenate(arr)
            iso2 = next((pr.get(k) for k in ("ISO_A2_EH", "ISO_A2", "WB_A2") if pr.get(k) and pr.get(k) != "-99"), None)
            out.append({"nama": names, "label": pr.get("NAME_ID") or pr.get("NAME"), "iso2": iso2, "poly": arr,
                        "bbox": (float(allp[:, 0].min()), float(allp[:, 1].min()), float(allp[:, 0].max()), float(allp[:, 1].max())),
                        "utama": (float(utama[:, 0].min()), float(utama[:, 1].min()), float(utama[:, 0].max()), float(utama[:, 1].max())),
                        "tengah": (float(utama[:, 0].mean()), float(utama[:, 1].mean()))})
        pickle.dump(out, open(pk, "wb")); _peta[skala] = out
        return out


def cari_negara(q, skala="110m"):
    k = _norm(q)
    if not k: return None
    for n in peta(skala):
        if k in n["nama"]: return n
    return next((n for n in peta(skala) if any(k in x for x in n["nama"] if len(x) > 3)), None)


def bendera(q):
    """country name / ISO code -> absolute path of its flag svg (downloaded once), or None"""
    k = str(q or "").strip()
    iso = k.lower() if re.fullmatch(r"[A-Za-z]{2}", k) else ((cari_negara(k) or {}).get("iso2") or "").lower()
    if not iso: return None
    p = os.path.join(DIR, "bendera", f"{iso}.svg")
    if not os.path.exists(p):
        try: _unduh(FLAG.format(iso), p)
        except Exception as e: print("bendera", iso, e); return None
    return p


if __name__ == "__main__":
    siapkan()
    print("peta:", len(peta("110m")), "/", len(peta("50m")), "negara · ilustrasi:", len(json.load(open(os.path.join(DIR, "fluentui-emoji", "indeks.json")))["nama"]), "nama")
    for q in sys.argv[1:]: print(q, "->", cari_emoji(q) or (cari_negara(q) or {}).get("label"))
