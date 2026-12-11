"""Kartu Gaya: one choice per style axis, matched to the niche mood, and kept different from every earlier video.

Rules
- Inside one account: a new card must differ from each of the account's last 30 cards in >= MIN_BEDA_AKUN axes.
- Across accounts: it must differ from every card of the last 400 (all accounts) in >= MIN_BEDA_GLOBAL axes.
- An account may pin a few axes ("ciri tetap", e.g. subtitle) so viewers recognise it; pinned axes are excluded from the count.
"""
import json, os, random, time, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config", "gaya.json")))
AXES = ["gaya_gambar", "palet", "font", "background", "ilustrasi", "tokoh", "gerak", "transisi", "subtitle", "layout", "kamera", "judul", "proporsi"]
MIN_BEDA_AKUN = 7
MIN_BEDA_GLOBAL = 4
RIWAYAT = os.path.join(ROOT, "data", "riwayat_gaya.json")

_fonts = None


def fonts_installed():
    global _fonts
    if _fonts is None:
        try:
            out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
            _fonts = {f.strip().lower() for line in out.splitlines() for f in line.split(",")}
        except Exception:
            _fonts = set()
    return _fonts


def options(axis):
    opts = CFG[axis]
    if axis == "font":
        have = fonts_installed()
        ok = [o for o in opts if o["title"].lower() in have]
        return ok or opts[:1]
    return opts


def get(axis, oid):
    for o in CFG[axis]:
        if o["id"] == oid: return o
    return CFG[axis][0]


def load_hist():
    try: return json.load(open(RIWAYAT))
    except Exception: return []


def save_hist(h):
    os.makedirs(os.path.dirname(RIWAYAT), exist_ok=True)
    json.dump(h[-2000:], open(RIWAYAT, "w"))


def beda(a, b, skip=()):
    return sum(1 for ax in AXES if ax not in skip and a.get(ax) != b.get(ax))


def _weights(axis, moods):
    out = []
    for o in options(axis):
        m = set(o.get("mood", []))
        if not m: out.append(1.5); continue
        hit = len(m & moods)
        if hit: out.append(1.0 + 4.0 * hit)
        elif axis == "tokoh" and o["id"].startswith("maskot"): out.append(0.0)   # a coin mascot never shows up in an animal/history video
        else: out.append(0.5)
    return out


def buat_kartu(akun_id, moods, tetap=None, rnd=None):
    """tetap: dict axis->id pinned by the account (ciri tetap)."""
    rnd = rnd or random.Random()
    moods = {m.lower() for m in (moods or [])}
    tetap = {k: v for k, v in (tetap or {}).items() if k in AXES and v}
    hist = load_hist()
    mine = [h["kartu"] for h in hist if h.get("akun") == akun_id][-30:]
    allc = [h["kartu"] for h in hist][-400:]
    best, best_score = None, -1
    need_a, need_g = MIN_BEDA_AKUN, MIN_BEDA_GLOBAL
    for attempt in range(600):
        if attempt in (300, 450):  # relax if the space is exhausted
            need_a -= 1; need_g = max(1, need_g - 1)
        k = {}
        for ax in AXES:
            if ax in tetap: k[ax] = tetap[ax]; continue
            opts = options(ax); w = _weights(ax, moods)
            k[ax] = rnd.choices(opts, weights=w)[0]["id"]
        # light palettes + neon illustration look muddy; dark-on-dark text is checked in render
        _override(k, tetap)
        if k["ilustrasi"] == "neon" and get("palet", k["palet"])["bg"].upper() > "#888888": continue
        da = min([beda(k, c, tetap) for c in mine] or [99]); dg = min([beda(k, c, tetap) for c in allc] or [99])
        if da >= need_a and dg >= need_g:
            return k
        sc = min(da, 9) * 10 + min(dg, 9)
        if sc > best_score: best, best_score = k, sc
    return best


def _override(k, tetap):
    """an art style may need a specific palette/background/etc. (chalkboard -> chalk palette, pixel -> pixel font...)"""
    from .motion.gaya_gambar import GAYA
    ov = (GAYA.get(k.get("gaya_gambar")) or (None, None, {}, None))[2]
    for ax, v in ov.items():
        if ax in tetap: continue
        if ax == "font" and v not in [o["id"] for o in options("font")]: continue
        k[ax] = v


def simpan_kartu(akun_id, kartu, judul=""):
    h = load_hist(); h.append({"akun": akun_id, "t": int(time.time()), "kartu": kartu, "judul": judul}); save_hist(h)


def ringkas(k):
    p = get("palet", k["palet"]); f = get("font", k["font"])
    return (f"gaya gambar {k.get('gaya_gambar')}, palet {p['id']} (bg {p['bg']}, aksen {p['acc']}), font {f['title']}/{f['body']}, background {k['background']}, "
            f"ilustrasi {k['ilustrasi']}, tokoh {k['tokoh']} ({k.get('proporsi')}), gerak {k['gerak']}, transisi {k['transisi']}, subtitle {k['subtitle']}, "
            f"layout {k['layout']}, judul {k.get('judul')}, kamera {k.get('kamera')}")


if __name__ == "__main__":
    for i in range(5):
        k = buat_kartu("uji", ["motivasi"]); print(ringkas(k)); simpan_kartu("uji", k)
