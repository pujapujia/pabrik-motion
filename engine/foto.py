"""Real photos with no copyright, no API key: Openverse (CC0 / Public Domain Mark only) and Wikimedia Commons (public domain / CC0 only).
Every photo is downloaded once into data/aset/foto/ and reused. A source list (title, license, page) is kept next to it.
Test on the VPS:  .venv/bin/python -m engine.foto "giraffe savanna" "eiffel tower" "steam locomotive"
"""
import hashlib, json, os, random, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "data", "aset", "foto")
UA = "PabrikMotion/1.0 (short educational videos; contact via github.com/pujapujia)"   # Wikimedia asks for a descriptive agent
OPENVERSE = "https://api.openverse.org/v1/images/"
COMMONS = "https://commons.wikimedia.org/w/api.php"
LISENSI_OK = ("cc0", "pdm", "public domain", "pd-", "pd ", "no restrictions", "no known copyright")
MIN_SISI = 700


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,image/*;q=0.9,*/*;q=0.5"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _kunci(q, arah): return hashlib.sha1(f"{q.lower().strip()}|{arah}".encode()).hexdigest()[:16]


def _openverse(q, arah):
    par = {"q": q, "license": "cc0,pdm", "category": "photograph", "page_size": 20, "mature": "false"}
    if arah in ("tall", "wide", "square"): par["aspect_ratio"] = arah
    js = json.loads(_get(OPENVERSE + "?" + urllib.parse.urlencode(par)))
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
           "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1400}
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
        json.dump({"q": q, "t": int(time.time()), "hasil": daftar[:20]}, open(idx, "w"), ensure_ascii=False)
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
                    tmp = p + ".tmp"; open(tmp, "wb").write(data); os.replace(tmp, p)
                    if not _valid(p): os.remove(p); continue
                    break
                except Exception as e:
                    print("unduh foto:", str(e)[:100], file=sys.stderr)
        if os.path.exists(p):
            if pakai is not None: pakai.add(p)
            return p
    return None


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
    for q in sys.argv[1:] or ["giraffe"]:
        p = cari(q); print(q, "->", p, info(p) if p else "(tidak ketemu)")
