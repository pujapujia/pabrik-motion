"""Accounts. One account = one email/person with its own YouTube, Facebook/Instagram and Threads keys + logins.
Locked per account: niche (exclusive: no two accounts can hold the same niche), narrator voice + settings, narrator persona."""
import json, os, re, shutil, time, uuid
from .store import Store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "data", "akun")
NICHE = json.load(open(os.path.join(ROOT, "config", "niche.json")))["niche"]
PERSONA = json.load(open(os.path.join(ROOT, "config", "narator.json")))["persona"]
os.makedirs(DIR, exist_ok=True)

DEFAULT = {"nama": "", "niche_id": None, "niche_custom": None, "narator": None, "persona": None,
           "platform": {"yt": True, "fb": True, "ig": True, "th": True}, "yt_privacy": "public",
           "jadwal": [], "auto": False, "format": "narasi", "pemeran": [], "durasi": 45, "musik": True, "balas_komentar": True, "ciri_tetap": {}, "riwayat": {"video": []}, "dibuat": 0}


def dir_akun(aid): return os.path.join(DIR, aid)


def _store(aid): return Store(os.path.join(dir_akun(aid), "akun.json"), DEFAULT)


def semua():
    out = []
    for aid in sorted(os.listdir(DIR)):
        p = os.path.join(DIR, aid, "akun.json")
        if os.path.exists(p):
            d = _store(aid).get(); d["id"] = aid; out.append(d)
    return sorted(out, key=lambda a: a.get("dibuat", 0))


def baca(aid):
    if not os.path.exists(os.path.join(DIR, aid, "akun.json")): return None
    d = _store(aid).get(); d["id"] = aid; return d


def ubah(aid, fn): return _store(aid).update(fn)


def buat(nama):
    aid = re.sub(r"[^a-z0-9]+", "_", nama.lower()).strip("_")[:24] or "akun"
    if os.path.exists(dir_akun(aid)): aid += "_" + uuid.uuid4().hex[:4]
    os.makedirs(dir_akun(aid), exist_ok=True)
    _store(aid).update(lambda d: d.update(nama=nama.strip(), dibuat=time.time()))
    return aid


def hapus(aid): shutil.rmtree(dir_akun(aid), ignore_errors=True)


# ---------------------------------------------------------------- niche lock
def niche_terkunci():
    """niche_id -> account id"""
    out = {}
    for a in semua():
        if a.get("niche_id"): out[a["niche_id"]] = a["id"]
    return out


def niche_by_id(nid):
    for n in NICHE:
        if n["id"] == nid: return n
    return None


def kategori():
    seen = []
    for n in NICHE:
        if n["kategori"] not in seen: seen.append(n["kategori"])
    return seen


def kunci_niche(aid, nid, custom_nama=None):
    lock = niche_terkunci()
    if custom_nama:
        nid = "custom_" + re.sub(r"[^a-z0-9]+", "_", custom_nama.lower()).strip("_")[:40]
    if lock.get(nid) and lock[nid] != aid:
        raise ValueError(f"Niche ini sudah dikunci akun {baca(lock[nid])['nama']}.")
    def f(d):
        d["niche_id"] = nid
        d["niche_custom"] = ({"id": nid, "nama": custom_nama, "kategori": "Custom", "mood": [], "butuh_sumber": True, "jenis": "edukasi"}
                             if custom_nama else None)
    ubah(aid, f); return nid


def lepas_niche(aid): ubah(aid, lambda d: d.update(niche_id=None, niche_custom=None))


def niche_akun(a):
    if not a.get("niche_id"): return None
    return a.get("niche_custom") or niche_by_id(a["niche_id"])


def catat_video(aid, rec):
    def f(d):
        d.setdefault("riwayat", {}).setdefault("video", []).append(rec)
        d["riwayat"]["video"] = d["riwayat"]["video"][-300:]
    ubah(aid, f)


def siap(a):
    """what is still missing before this account can make videos"""
    kurang = []
    if not a.get("niche_id"): kurang.append("niche")
    if a.get("format") == "sketsa":
        pm = a.get("pemeran", [])
        if len(pm) < 2: kurang.append("minimal 2 pemeran ayam")
        if any(not p.get("voice") for p in pm): kurang.append("suara tiap pemeran")
    else:
        if not a.get("narator"): kurang.append("suara narator")
        if not a.get("persona"): kurang.append("gaya narator")
    return kurang


def tambah_pemeran(aid, nama, sifat=""):
    import random, re as _re
    from engine.motion.tokoh import WARNA_AYAM, AKSESORI
    def f(d):
        pm = d.setdefault("pemeran", [])
        used_w = {p.get("warna") for p in pm}; used_a = {p.get("aksesori") for p in pm}
        w = random.choice([x for x in WARNA_AYAM if x not in used_w] or list(WARNA_AYAM))
        ak = random.choice([x for x in AKSESORI if x not in used_a] or AKSESORI)
        pid = _re.sub(r"[^a-z0-9]+", "", nama.lower())[:12] or f"ayam{len(pm) + 1}"
        while any(p["id"] == pid for p in pm): pid += "x"
        pm.append({"id": pid, "nama": nama.strip()[:20], "sifat": sifat.strip()[:200], "warna": w, "aksesori": ak, "voice": None})
        return len(pm) - 1
    return ubah(aid, f)


def ganti_tampilan(aid, i):
    import random
    from engine.motion.tokoh import WARNA_AYAM, AKSESORI
    def f(d):
        p = d["pemeran"][i]; others = [x for j, x in enumerate(d["pemeran"]) if j != i]
        p["warna"] = random.choice([w for w in WARNA_AYAM if w not in {o.get("warna") for o in others} and w != p.get("warna")] or list(WARNA_AYAM))
        p["aksesori"] = random.choice([x for x in AKSESORI if x != p.get("aksesori")])
    ubah(aid, f)


# ---------------------------------------------------------------- platforms (each account has its own keys/tokens)
def yt(aid):
    from .youtube import YT
    return YT(dir_akun(aid))


def meta(aid):
    from .meta import Meta
    return Meta(dir_akun(aid))


def threads(aid):
    from .threads import Threads
    return Threads(dir_akun(aid))


def status_platform(aid):
    out = {}
    try: out["yt"] = yt(aid).channel() if yt(aid).creds() else None
    except Exception: out["yt"] = None
    m = meta(aid)
    try:
        p = m._page() if m.data().get("page_id") else None
        out["fb"] = p["name"] if p else None; out["ig"] = ("@" + p["ig"]["username"]) if p and p.get("ig") else None
    except Exception: out["fb"] = out["ig"] = None
    out["th"] = threads(aid).label()
    return out
