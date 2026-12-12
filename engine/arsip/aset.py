"""Aset asli Arsip Sinematik. Urutan sumber: gudang lokal (bank) → Wikimedia Commons (PD/CC0) → Openverse (CC0/PDM).
Tanpa kunci API. Foto diunduh SEKALI, dikompres, dipotong objeknya (untuk 3D), lalu disimpan di bank
supaya topik serupa tidak perlu cari ulang."""
import hashlib, json, os, re, time, threading
import cv2, numpy as np, requests
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BANK = os.path.join(ROOT, "data", "aset", "arsip_bank"); os.makedirs(BANK, exist_ok=True)

UA = "PabrikMotion/1.2 (https://github.com/pujapujia/pabrik-motion; educational shorts) python-requests"
BANKJS = os.path.join(BANK, "bank.json")
_kunci = threading.Lock()
_last = [0.0]
PD = re.compile(r"public domain|^pd|cc0|cc-zero|no restrictions|pdm", re.I)


def _get(url, **kw):
    gap = time.time() - _last[0]
    if gap < 1.0: time.sleep(1.0 - gap)
    for i in range(4):
        _last[0] = time.time()
        r = requests.get(url, headers={"User-Agent": UA, **kw.pop("headers", {})}, timeout=40, **kw)
        if r.status_code in (429, 503): time.sleep(4 * (i + 1)); continue
        return r
    return r


def norm(s): return re.sub(r"[^0-9a-z ]", " ", s.lower()).split()


# ---------------------------------------------------------------- bank
def _bank():
    try: return json.load(open(BANKJS))
    except Exception: return {}


def _bank_simpan(b):
    tmp = BANKJS + ".tmp"; json.dump(b, open(tmp, "w"), ensure_ascii=False); os.replace(tmp, BANKJS)


def dari_bank(q, dipakai):
    kata = set(norm(q)) - {"photograph", "photo", "image", "picture", "the", "of", "a", "in"}
    if not kata: return None
    best, skor = None, 0
    for item in _bank().values():
        if item["file"] in dipakai or not os.path.exists(os.path.join(BANK, item["file"])): continue
        s = len(kata & set(item["kata"])) / len(kata)
        if s > skor: best, skor = item, s
    return best if skor >= 0.75 else None


# ---------------------------------------------------------------- sumber
def _commons(q, n=12):
    r = _get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{q} filetype:bitmap",
        "gsrlimit": n, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1920})
    if r.status_code != 200: return []
    out = []
    for p in (r.json().get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata", {})
        lis = (md.get("LicenseShortName", {}).get("value", "") + " " + md.get("License", {}).get("value", "")).strip()
        if not PD.search(lis) or ii.get("width", 0) < 500: continue
        out.append({"url": ii.get("thumburl") or ii["url"], "w": ii.get("width"), "h": ii.get("height"), "judul": p.get("title", ""),
                    "sumber": ii.get("descriptionurl", ""), "lisensi": lis[:60], "penulis": re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", ""))[:80],
                    "skor_urut": p.get("index", 99)})
    return sorted(out, key=lambda x: x["skor_urut"])


def _openverse(q, n=12):
    r = _get("https://api.openverse.org/v1/images/", params={"q": q, "license": "cc0,pdm", "page_size": n, "mature": "false"})
    if r.status_code != 200: return []
    return [{"url": x["url"], "w": x.get("width") or 0, "h": x.get("height") or 0, "judul": x.get("title", ""), "sumber": x.get("foreign_landing_url", ""),
             "lisensi": x.get("license", ""), "penulis": x.get("creator", "") or ""} for x in r.json().get("results", []) if (x.get("width") or 800) >= 500]


def _sederhana(q):
    k = [w for w in q.split() if not re.fullmatch(r"\d{3,4}|photograph|photo|image|portrait|old|vintage", w, re.I)]
    return " ".join(k[:3])


def cari(q, jenis, dipakai):
    for fn in (_commons, _openverse):
        for qq in dict.fromkeys([q, _sederhana(q)]):
            if not qq: continue
            try: hasil = fn(qq)
            except Exception as e: print("aset:", fn.__name__, type(e).__name__); hasil = []   # jangan cetak pesan: bisa memuat URL berisi kunci
            hasil = [h for h in hasil if h["url"] not in dipakai]
            if jenis == "potret": hasil.sort(key=lambda h: 0 if (h["h"] or 0) >= (h["w"] or 1) else 1)
            if hasil: return hasil[0]
    return None


# ---------------------------------------------------------------- olah gambar
def _besar(im, maks=2000, min_=1500):
    h, w = im.shape[:2]; s = 1.0
    if max(h, w) > maks: s = maks / max(h, w)
    elif max(h, w) < min_: s = min_ / max(h, w)
    if s != 1.0:
        im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4)
        if s > 1.4:
            bl = cv2.GaussianBlur(im, (0, 0), 1.6); im = cv2.addWeighted(im, 1.45, bl, -0.45, 0)
    return im


def _abu(im):
    b, g, r = [c.astype(np.int16) for c in cv2.split(cv2.resize(im, (64, 64)))]
    return max(np.abs(b - g).mean(), np.abs(g - r).mean()) < 6


def _duotone(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    g = np.clip((g - 0.5) * 1.12 + 0.5, 0, 1)[..., None]
    d, t = np.array((36, 30, 24), np.float32), np.array((212, 234, 246), np.float32)
    return (d + (t - d) * g).astype(np.uint8)


_sesi = {}


def _potong(im, manusia):
    try:
        from rembg import remove, new_session
    except Exception:
        return None
    nama = "u2net_human_seg" if manusia else "isnet-general-use"
    if nama not in _sesi: _sesi[nama] = new_session(nama)
    a = remove(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), session=_sesi[nama], post_process_mask=True)[..., 3]
    cover = (a > 20).mean()
    if not 0.05 < cover < 0.8: return None
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > 20).astype(np.uint8))
    if n > 1 and st[1:, cv2.CC_STAT_AREA].max() < 0.6 * (a > 20).sum(): return None   # objek terpecah-pecah → tidak dipakai
    return a


def _lapis(im, a, dasar):
    cv2.imwrite(dasar + "_fg.png", np.dstack([im, a]))
    h, w = a.shape
    big = cv2.dilate((a > 20).astype(np.uint8) * 255, np.ones((31, 31), np.uint8))
    sm = cv2.resize(im, None, fx=0.25, fy=0.25); ms = cv2.resize(big, (sm.shape[1], sm.shape[0]))
    bg = cv2.inpaint(sm, ms, 12, cv2.INPAINT_TELEA)
    bg = cv2.GaussianBlur(cv2.resize(bg, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), 3)
    cv2.imwrite(dasar + "_bg.jpg", np.where(big[..., None] > 0, bg, im), [cv2.IMWRITE_JPEG_QUALITY, 88])


def pastikan_blur(path):
    """latar buram dihitung sekali (jauh lebih cepat daripada blur CSS di setiap frame)."""
    out = os.path.splitext(path)[0] + "_blur.jpg"
    if not os.path.exists(out):
        im = cv2.imread(path)
        if im is None: return None
        h, w = im.shape[:2]; im = cv2.resize(im, (540, max(1, int(540 * h / w))), interpolation=cv2.INTER_AREA)
        im = cv2.GaussianBlur(im, (0, 0), 7)
        cv2.imwrite(out, im, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return out


def unduh_olah(hit, q, jenis):
    r = _get(hit["url"])
    if r.status_code != 200 or len(r.content) < 5000: return None
    im = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
    if im is None: return None
    return simpan_ke_bank(im, q, jenis, hit)


def simpan_ke_bank(im, q, jenis, meta):
    im = _besar(im)
    if _abu(im) and jenis != "dokumen": im = _duotone(im)
    kode = hashlib.sha1((meta.get("url") or meta.get("judul", "") or q).encode()).hexdigest()[:12]
    dasar = os.path.join(BANK, kode)
    cv2.imwrite(dasar + ".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])
    item = {"file": kode + ".jpg", "w": im.shape[1], "h": im.shape[0], "kata": norm(q + " " + meta.get("judul", "")),
            "judul": meta.get("judul", ""), "sumber": meta.get("sumber", ""), "lisensi": meta.get("lisensi", ""), "penulis": meta.get("penulis", "")}
    if jenis in ("foto", "potret", "penutup"):
        a = _potong(im, jenis == "potret")
        if a is not None:
            _lapis(im, a, dasar); item["fg"] = kode + "_fg.png"; item["bg"] = kode + "_bg.jpg"
    with _kunci:
        b = _bank(); b[kode] = item; _bank_simpan(b)
    return item


def gambar_untuk(q, jenis, dipakai):
    """→ item bank (file relatif di BANK) atau None."""
    if not q: return None
    it = dari_bank(q, dipakai)
    if it: return it
    hit = cari(q, jenis, dipakai)
    if not hit: return None
    dipakai.add(hit["url"])
    try: return unduh_olah(hit, q, jenis)
    except Exception as e: print("aset unduh:", type(e).__name__); return None
