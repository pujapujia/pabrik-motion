"""Real photos with no copyright, no API key: Openverse (CC0 / Public Domain Mark only) and Wikimedia Commons (public domain / CC0 only).
Every photo is downloaded once into data/aset/foto/ and reused. A source list (title, license, page) is kept next to it.
Fill the local store once (list in config/foto_bank.txt):  .venv/bin/python -m engine.foto --bank
Test a search on the VPS:  .venv/bin/python -m engine.foto "giraffe savanna" "eiffel tower" "steam locomotive"
Photos are shrunk (long side <= 1920) and saved as compact JPEG; a later search reuses a stored photo whose subject words match,
so the same subject never needs the internet twice.
"""
import hashlib, json, os, random, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "data", "aset", "foto")
UA = "PabrikMotion/1.1 (https://github.com/pujapujia/pabrik-motion; educational shorts bot) python-urllib"   # Wikimedia asks for a descriptive agent with contact
OPENVERSE = "https://api.openverse.org/v1/images/"
COMMONS = "https://commons.wikimedia.org/w/api.php"
LISENSI_OK = ("cc0", "pdm", "public domain", "pd-", "pd ", "no restrictions", "no known copyright")
MIN_SISI = 700


_terakhir_unduh = [0.0]


def _get(url, timeout=20, coba=4):
    """GET with polite pacing (>= 1 s between requests) and back-off on 429 / 503 (rate limits)"""
    import urllib.error
    for n in range(coba):
        tunggu = 1.0 - (time.time() - _terakhir_unduh[0])
        if tunggu > 0: time.sleep(tunggu)
        _terakhir_unduh[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,image/*;q=0.9,*/*;q=0.5"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == coba - 1: raise
            ra = e.headers.get("Retry-After") if e.headers else None
            time.sleep(min(30, float(ra)) if ra and ra.replace(".", "").isdigit() else 3 * (n + 1) ** 2)


def _kunci(q, arah): return hashlib.sha1(f"{q.lower().strip()}|{arah}".encode()).hexdigest()[:16]


def _openverse(q, arah):
    par = {"q": q, "license": "cc0,pdm", "category": "photograph", "page_size": 20, "mature": "false"}
    if arah in ("tall", "wide", "square"): par["aspect_ratio"] = arah
    js = json.loads(_get(OPENVERSE + "?" + urllib.parse.urlencode(par)))
    if len(js.get("results", [])) < 3:          # history / abstract topics: allow old artworks and illustrations (still CC0 / public domain)
        par.pop("category", None); js = json.loads(_get(OPENVERSE + "?" + urllib.parse.urlencode(par)))
    out = []
    for r in js.get("results", []):
        if (r.get("license") or "").lower() not in ("cc0", "pdm") or r.get("mature"): continue
        if (r.get("filetype") or "jpg").lower() not in ("jpg", "jpeg", "png", "webp"): continue
        if min(r.get("width") or 0, r.get("height") or 0) and min(r["width"], r["height"]) < MIN_SISI: continue
        out.append({"url": r.get("url"), "cadangan": r.get("thumbnail"), "judul": r.get("title"), "lisensi": r.get("license"),
                    "halaman": r.get("foreign_landing_url"), "sumber": "openverse/" + str(r.get("provider") or r.get("source"))})
    return out


def _commons(q, arah):
    par = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 30,
           "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1280}
    js = json.loads(_get(COMMONS + "?" + urllib.parse.urlencode(par)))
    pages = sorted((js.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata") or {}
        lis = ((md.get("LicenseShortName") or {}).get("value") or "").lower()
        if not any(k in lis for k in LISENSI_OK) and (md.get("Copyrighted") or {}).get("value") != "False": continue
        if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"): continue
        w, h = ii.get("width") or 0, ii.get("height") or 0
        if min(w, h) < MIN_SISI: continue
        if arah == "tall" and w > h * 1.1: continue
        if arah == "wide" and h > w * 1.1: continue
        out.append({"url": ii.get("thumburl") or ii.get("url"), "cadangan": ii.get("url"), "judul": p.get("title"), "lisensi": lis,
                    "halaman": ii.get("descriptionurl"), "sumber": "wikimedia commons"})
    return out


def cari(q, arah="", pakai=None, seed=0):
    """search text (English is best) -> local jpg path of a free-to-use photo, or None.
    arah: tall|wide|square|'' ; pakai: set of paths already used in this video (to avoid repeats)."""
    q = re.sub(r"\s+", " ", str(q or "")).strip()
    if not q: return None
    os.makedirs(DIR, exist_ok=True)
    p = _dari_bank(q, arah, pakai)            # photo already in the local store: no internet needed
    if p: return p
    k = _kunci(q, arah); idx = os.path.join(DIR, k + ".json")
    try: daftar = json.load(open(idx))
    except Exception:
        daftar = []
        for f in (_openverse, _commons):
            try: daftar += f(q, arah)
            except Exception as e: print(f"foto {f.__name__} '{q}':", str(e)[:120], file=sys.stderr)
            if len(daftar) >= 8: break
        if not daftar and arah:   # nothing in that shape: any shape
            return cari(q, "", pakai, seed)
        if daftar: json.dump({"q": q, "t": int(time.time()), "hasil": daftar[:20]}, open(idx, "w"), ensure_ascii=False)
        daftar = {"hasil": daftar[:20]}
    hasil = daftar.get("hasil", []) if isinstance(daftar, dict) else daftar
    for i in range(len(hasil)):                       # best matches first; skip photos this video already used
        r = hasil[i]; p = os.path.join(DIR, f"{k}_{i}.jpg")
        if pakai is not None and p in pakai: continue
        if not os.path.exists(p):
            for u in (r.get("url"), r.get("cadangan")):
                if not u: continue
                try:
                    data = _get(u, timeout=40)
                    if len(data) < 15000: continue           # error page / tiny image
                    if not _simpan_ringan(data, p): continue
                    _bank_tambah(q, p)
                    break
                except Exception as e:
                    print("unduh foto:", str(e)[:100], file=sys.stderr)
        if os.path.exists(p):
            if pakai is not None: pakai.add(p)
            return p
    return None


BANK = os.path.join(DIR, "bank.json")
_bank = None
KATA_BUANG = {"the", "a", "an", "of", "in", "on", "and", "with", "at", "photo", "picture", "image", "close", "up", "closeup"}


def _kata(q): return [w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in KATA_BUANG and len(w) > 1]


def _bank_muat():
    global _bank
    if _bank is None:
        try: _bank = json.load(open(BANK))
        except Exception: _bank = {}
    return _bank


def _bank_tambah(q, path):
    b = _bank_muat(); im = None
    try:
        import cv2; im = cv2.imread(path); h, w = im.shape[:2]
    except Exception: h = w = 0
    b[os.path.basename(path)] = {"kata": _kata(q), "q": q, "w": w, "h": h}
    tmp = BANK + ".tmp"; json.dump(b, open(tmp, "w")); os.replace(tmp, BANK)


def _dari_bank(q, arah, pakai):
    """reuse a stored photo whose subject words cover the main words of the search (first word = subject)"""
    ws = _kata(q)
    if not ws: return None
    b = _bank_muat(); cocok = []
    for f, r in b.items():
        kt = set(r.get("kata", []))
        if not kt or not kt.issubset(set(ws)) and not set(ws).issubset(kt): continue   # "giraffe" serves "giraffe savanna" and the reverse
        p = os.path.join(DIR, f)
        if not os.path.exists(p) or (pakai is not None and p in pakai): continue
        if arah == "tall" and r.get("w", 0) > r.get("h", 0) * 1.1: continue
        cocok.append((len(kt & set(ws)), f, p))
    if not cocok: return None
    best = max(x[0] for x in cocok)
    p = random.choice([x[2] for x in cocok if x[0] == best])      # vary between videos
    if pakai is not None: pakai.add(p)
    return p


def _simpan_ringan(data, p):
    """decode, shrink (long side <= 1920, enough for a full-screen 1080x1920 frame), save as compact JPEG without metadata"""
    try:
        import numpy as np, cv2
        im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if im is None or min(im.shape[:2]) < 400: return False
        h, w = im.shape[:2]; k = min(1.0, 1920 / max(h, w))
        if k < 1: im = cv2.resize(im, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 82, cv2.IMWRITE_JPEG_OPTIMIZE, 1])
        if not ok: return False
        tmp = p + ".tmp"; open(tmp, "wb").write(buf.tobytes()); os.replace(tmp, p)
        return True
    except Exception as e:
        print("simpan foto:", str(e)[:100], file=sys.stderr); return False


def isi_bank(per_subjek=3, jeda=3.0):
    """download the subjects listed in config/foto_bank.txt once (skips what is already stored). Safe to re-run."""
    os.makedirs(DIR, exist_ok=True)
    daftar = [l.strip() for l in open(os.path.join(ROOT, "config", "foto_bank.txt"), encoding="utf-8") if l.strip() and not l.startswith("#")]
    for n, q in enumerate(daftar, 1):
        b = _bank_muat(); ada = sum(1 for r in b.values() if r.get("q") == q)
        pakai = set()
        for _ in range(max(0, per_subjek - ada)):
            k = _kunci(q, ""); idx = os.path.join(DIR, k + ".json")
            try: hasil = json.load(open(idx)).get("hasil", [])
            except Exception: hasil = None
            if hasil is None:
                hasil = []
                for f in (_commons, _openverse):      # Commons first: generous limits, keeps Openverse for live searches
                    try: hasil += f(q, "")
                    except Exception as e: print(f"  {f.__name__}: {str(e)[:80]}")
                    if len(hasil) >= 8: break
                if hasil: json.dump({"q": q, "t": int(time.time()), "hasil": hasil[:20]}, open(idx, "w"), ensure_ascii=False)
                time.sleep(jeda)
            got = False
            for i, r in enumerate(hasil):
                p = os.path.join(DIR, f"{k}_{i}.jpg")
                if os.path.exists(p) or p in pakai: continue
                for u in (r.get("url"), r.get("cadangan")):
                    try:
                        if u and _simpan_ringan(_get(u, timeout=40), p): _bank_tambah(q, p); got = True; break
                    except Exception: pass
                time.sleep(2.0)
                if got: pakai.add(p); break
            if not got: break
        print(f"[{n}/{len(daftar)}] {q}: {sum(1 for r in _bank_muat().values() if r.get('q') == q)} foto")
    tot = sum(os.path.getsize(os.path.join(DIR, f)) for f in os.listdir(DIR) if f.endswith(".jpg"))
    print(f"Gudang foto: {len(_bank_muat())} foto, {tot / 1e6:.0f} MB")


def _valid(p):
    try:
        import cv2
        im = cv2.imread(p)
        return im is not None and min(im.shape[:2]) >= 400
    except Exception:
        return False


def info(path):
    """source and license of a downloaded photo (for the job's credits file)"""
    base = os.path.basename(path); k, _, i = base.rpartition("_")
    try:
        d = json.load(open(os.path.join(DIR, k + ".json"))); r = d["hasil"][int(i.split(".")[0])]
        return {"cari": d.get("q"), "judul": r.get("judul"), "lisensi": r.get("lisensi"), "halaman": r.get("halaman"), "sumber": r.get("sumber")}
    except Exception:
        return {}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--bank"]:
        isi_bank(); sys.exit(0)
    for q in sys.argv[1:] or ["giraffe"]:
        p = cari(q); print(q, "->", p, info(p) if p else "(tidak ketemu)")
