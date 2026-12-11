"""Art styles ('gaya gambar'): the scene is drawn as usual, then turned into a different 2D look per frame with OpenCV
(work at half size for speed; captions are drawn afterwards so they stay sharp).
Some styles also change how things are drawn (silhouette, rubber-hose limbs, chibi), the palette/background, or the frame rate
(cut-out / vintage / frame-by-frame hold drawings at 8-12 fps)."""
import zlib, json
import math
import numpy as np
import cv2

# id: (label, moods, overrides for the style card, held fps or None)
GAYA = {
    "kartun":        ("Cartoon 2D", ["komedi", "anak", "hiburan"], {}, None),
    "anime":         ("Anime-ish cel 2D", ["anak muda", "game", "romansa"], {"ilustrasi": "flat"}, None),
    "chibi":         ("Chibi", ["anak", "komedi", "hewan"], {"proporsi": "chibi"}, None),
    "cat_air_lembut": ("Cat air lembut (pedesaan)", ["alam", "renungan", "kehidupan", "kata-kata"], {"palet": "earth"}, None),
    "papercraft":    ("Papercraft 2D", ["anak", "edukasi", "keseharian"], {"ilustrasi": "bayangan"}, 12),
    "cutout":        ("Cutout animation", ["komedi", "sejarah", "unik"], {"ilustrasi": "bayangan"}, 10),
    "flat":          ("Flat design", ["bisnis", "teknologi", "edukasi"], {"ilustrasi": "flat"}, None),
    "vektor":        ("Vector animation", ["teknologi", "bisnis", "keuangan"], {"ilustrasi": "garis_tepi"}, None),
    "motion":        ("Motion graphics 2D", ["keuangan", "fakta", "berita"], {}, None),
    "whiteboard":    ("Whiteboard animation", ["edukasi", "bisnis", "produktivitas"], {"palet": "mono_merah", "background": "glow"}, None),
    "tangan":        ("Hand-drawn", ["kehidupan", "kata-kata", "anak"], {}, 12),
    "frame_by_frame": ("Frame-by-frame", ["komedi", "hiburan"], {"ilustrasi": "garis_tepi"}, 12),
    "cat_air":       ("Watercolor", ["kata-kata", "renungan", "alam", "kecantikan"], {}, None),
    "sketsa":        ("Sketch / pensil", ["sejarah", "misteri", "edukasi"], {}, 12),
    "komik":         ("Comic book", ["hiburan", "fakta", "komedi", "olahraga"], {"ilustrasi": "garis_tepi"}, None),
    "manga":         ("Manga hitam-putih", ["misteri", "anak muda", "game"], {"ilustrasi": "garis_tepi"}, None),
    "storyboard":    ("Storyboard", ["bisnis", "sejarah", "edukasi"], {}, 8),
    "minimalis":     ("Minimalist 2D", ["kata-kata", "renungan", "psikologi"], {"ilustrasi": "flat", "background": "glow"}, None),
    "vintage":       ("Vintage cartoon", ["nostalgia", "sejarah", "komedi"], {"palet": "retro70"}, 12),
    "rubber_hose":   ("Rubber hose 1930-an", ["komedi", "nostalgia", "hiburan"], {"palet": "retro70", "gerak": "memantul"}, 12),
    "siluet":        ("Silhouette", ["renungan", "kata-kata", "motivasi", "misteri"], {"palet": "senja", "background": "gradasi"}, None),
    "wayang":        ("Shadow puppet (wayang)", ["budaya", "sejarah", "agama", "renungan"], {"palet": "langit_malam", "background": "sorot"}, 10),
    "kolase":        ("Collage", ["berita", "fakta", "sejarah", "unik"], {"background": "koran"}, 10),
    "boneka_kertas": ("Paper puppet", ["anak", "dongeng", "budaya"], {"ilustrasi": "bayangan"}, 8),
    "doodle":        ("Doodle", ["produktivitas", "edukasi", "keseharian"], {"background": "buku_catatan", "ilustrasi": "doodle"}, 12),
    "pixel":         ("Pixel art", ["game", "teknologi", "nostalgia"], {"font": "pixel"}, 12),
    "retro":         ("Retro 2D / CRT", ["nostalgia", "game", "teknologi"], {"palet": "neon_gelap"}, None),
    "explainer":     ("Educational explainer", ["edukasi", "sains", "keuangan"], {"ilustrasi": "flat"}, None),
    "buku_anak":     ("Children's book", ["anak", "parenting", "dongeng"], {"palet": "pastel"}, None),
    "lukisan_minyak": ("Oil painting 2D", ["sejarah", "budaya", "agama", "renungan"], {}, None),
    "pastel":        ("Pastel illustration", ["kecantikan", "parenting", "romansa"], {"palet": "pastel"}, None),
    "kapur":         ("Chalkboard", ["edukasi", "matematika", "sekolah"], {"palet": "papan_tulis", "background": "kapur"}, None),
    "tinta":         ("Ink wash (sumi-e)", ["renungan", "spiritual", "budaya", "kata-kata"], {}, None),
    "cel":           ("Cel-shaded 2D", ["game", "hiburan", "olahraga"], {"ilustrasi": "garis_tepi"}, None),
    "parallax":      ("Parallax 2D", ["alam", "kehidupan", "geografi"], {"kamera": "parallax"}, None),
    "dua_setengah_d": ("2.5D", ["teknologi", "bisnis", "sains"], {"kamera": "parallax"}, None),
    "lofi":          ("Lo-fi 2D", ["renungan", "kata-kata", "produktivitas", "kehidupan"], {"palet": "senja"}, None),
    "dark_fantasy":  ("Dark fantasy 2D", ["misteri", "sejarah", "game"], {"palet": "langit_malam", "background": "sorot"}, None),
}
_cache = {}


def _tex(kind, h, w, seed=0):
    key = (kind, h, w, seed)
    if key in _cache: return _cache[key]
    rng = np.random.default_rng(seed + zlib.crc32(kind.encode()) % 1000)
    if kind == "kertas":
        n = rng.standard_normal((h // 4, w // 4)).astype(np.float32); n = cv2.resize(n, (w, h)); n = cv2.GaussianBlur(n, (0, 0), 2)
        f = rng.standard_normal((h, w)).astype(np.float32) * 0.35; t = 1.0 + 0.035 * n + 0.02 * f
    elif kind == "noise":
        t = rng.standard_normal((h, w)).astype(np.float32)
    elif kind == "arsir":  # pencil hatching
        t = np.ones((h, w), np.float32); yy, xx = np.mgrid[0:h, 0:w]
        t = (np.sin((xx + yy) * 0.9) > 0.6).astype(np.float32)
    else:
        t = np.ones((h, w), np.float32)
    _cache[key] = t; return t


def _gray(im): return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


def _edges(im, lo=60, hi=150, k=2):
    e = cv2.Canny(_gray(im), lo, hi)
    if k > 1: e = cv2.dilate(e, np.ones((k, k), np.uint8))
    return e > 0


def _poster(im, n):
    step = 256 // n; return (im // step) * step + step // 2


def _mul(im, t):
    return np.clip(im.astype(np.float32) * t[..., None], 0, 255).astype(np.uint8)


def _vignette(im, s=0.55):
    h, w = im.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    d = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    key = ("vig", h, w, s)
    if key not in _cache: _cache[key] = np.clip(1 - s * d * 0.6, 0.25, 1).astype(np.float32)
    return _mul(im, _cache[key])


def _grain(im, n, amt=10):
    h, w = im.shape[:2]; rng = np.random.default_rng(n)
    g = rng.integers(-amt, amt + 1, (h, w, 1), dtype=np.int16)
    return np.clip(im.astype(np.int16) + g, 0, 255).astype(np.uint8)


def _boil(im, n, amp=1.6):
    """'boiling' lines like hand-drawn frame-by-frame: smooth random displacement that changes every held frame."""
    h, w = im.shape[:2]; rng = np.random.default_rng(n)
    dx = cv2.resize(rng.standard_normal((h // 24 + 1, w // 24 + 1)).astype(np.float32), (w, h)) * amp
    dy = cv2.resize(rng.standard_normal((h // 24 + 1, w // 24 + 1)).astype(np.float32), (w, h)) * amp
    key = ("grid", h, w)
    if key not in _cache:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); _cache[key] = (xx, yy)
    xx, yy = _cache[key]
    return cv2.remap(im, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def _halftone(gray, cell=6, dark=(30, 30, 30), light=None):
    h, w = gray.shape
    small = cv2.resize(gray, (w // cell, h // cell), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    yy, xx = np.mgrid[0:h, 0:w]; cy = (yy % cell) - cell / 2; cx = (xx % cell) - cell / 2
    r = np.sqrt(cx ** 2 + cy ** 2) / (cell / 2)
    lv = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    return r < (1 - lv) * 1.15


def terapkan(im, gaya, n, t, seed=0, bg=None):
    """im: BGR uint8 (half size). Returns BGR uint8."""
    held = n
    if gaya in ("kartun", "motion", "flat", "explainer", "vektor", None, ""):
        if gaya == "kartun":
            e = _edges(im, 40, 120, 3); im = im.copy(); im[e] = (im[e] * 0.15).astype(np.uint8)
        return im
    if gaya == "anime":
        base = cv2.bilateralFilter(im, 7, 40, 7); base = _poster(base, 4)
        hsv = cv2.cvtColor(base, cv2.COLOR_BGR2HSV); hsv[..., 1] = np.clip(hsv[..., 1] * 1.35, 0, 255).astype(np.uint8); base = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        h, w = base.shape[:2]; grad = np.linspace(1.12, 0.88, h, dtype=np.float32)[:, None]   # anime-style light falloff
        base = np.clip(base.astype(np.float32) * grad[..., None], 0, 255).astype(np.uint8)
        glow = cv2.GaussianBlur(base, (0, 0), 10); base = cv2.addWeighted(base, 0.8, glow, 0.3, 0)
        e = _edges(im, 50, 140, 1); base[e] = (base[e] * 0.25).astype(np.uint8); return base
    if gaya == "chibi":
        e = _edges(im, 40, 120, 3); im = im.copy(); im[e] = (im[e] * 0.2).astype(np.uint8); return im
    if gaya in ("cat_air", "cat_air_lembut"):
        b = cv2.edgePreservingFilter(cv2.bilateralFilter(im, 9, 70, 9), flags=1, sigma_s=50, sigma_r=0.4)
        b = _poster(b, 7)
        bleed = cv2.GaussianBlur(b, (0, 0), 5); b = cv2.addWeighted(b, 0.55, bleed, 0.45, 0)
        white = np.full_like(b, 250); b = cv2.addWeighted(b, 0.8, white, 0.2, 0)          # thin washes, paper shows through
        e = cv2.Canny(_gray(im), 30, 90); e = cv2.GaussianBlur(e.astype(np.float32), (0, 0), 2.2) / 255
        b = np.clip(b.astype(np.float32) * (1 - 0.55 * e[..., None]), 0, 255).astype(np.uint8)   # pigment pooling at edges
        blot = cv2.resize(_tex("noise", im.shape[0] // 30, im.shape[1] // 30, seed + 12), (im.shape[1], im.shape[0]))
        blot = cv2.GaussianBlur(blot, (0, 0), 12)
        b = np.clip(b.astype(np.float32) * (1 + 0.07 * blot[..., None]), 0, 255).astype(np.uint8)
        b = _mul(b, _tex("kertas", *im.shape[:2], seed) ** 1.5)
        if gaya == "cat_air_lembut":
            warm = np.full_like(b, (170, 215, 255)); b = cv2.addWeighted(b, 0.9, warm, 0.1, 0)
        return b
    if gaya in ("papercraft", "cutout", "boneka_kertas", "kolase"):
        p = _poster(cv2.bilateralFilter(im, 9, 60, 9), 4)
        e = _edges(p, 25, 80, 2)
        mask = cv2.dilate(e.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        sh = np.roll(np.roll(mask, 7, 0), 7, 1)
        p = p.copy(); p[sh & ~mask] = (p[sh & ~mask] * 0.55).astype(np.uint8)       # cast shadow of cut pieces
        p[e] = np.clip(p[e].astype(np.int16) + 70, 0, 255).astype(np.uint8)         # light cut edge
        fib = _tex("kertas", *im.shape[:2], seed + 1) ** 3
        p = _mul(p, fib)
        if held is not None:  # stop-motion jitter of the whole board
            rng = np.random.default_rng(held); h, w = p.shape[:2]
            M = cv2.getRotationMatrix2D((w / 2, h / 2), float(rng.uniform(-0.6, 0.6)), 1.0); M[:, 2] += rng.uniform(-2, 2, 2)
            p = cv2.warpAffine(p, M, (w, h), borderMode=cv2.BORDER_REFLECT)
        if gaya == "kolase":
            rng = np.random.default_rng(seed + 3); h, w = p.shape[:2]
            for _ in range(5):  # torn newspaper scraps
                x, y = int(rng.integers(0, w - 120)), int(rng.integers(0, h // 2)); ww, hh = int(rng.integers(60, 140)), int(rng.integers(30, 70))
                sub = p[y:y + hh, x:x + ww].astype(np.float32); sub = sub * 0.5 + 115
                for yy in range(4, hh, 8): sub[yy:yy + 3, 4:ww - 4] *= 0.75
                p[y:y + hh, x:x + ww] = sub.astype(np.uint8)
            p = _grain(p, held, 6)
        return p
    if gaya in ("tangan", "frame_by_frame", "doodle"):
        b = _boil(im, held, 1.8 if gaya != "doodle" else 1.2)
        e = _edges(b, 50, 130, 2); b = b.copy(); b[e] = (b[e] * 0.2).astype(np.uint8)
        return _mul(b, _tex("kertas", *im.shape[:2], seed + 2)) if gaya == "tangan" else b
    if gaya == "sketsa":
        g = _gray(_boil(im, held, 1.2)); inv = 255 - g; bl = cv2.GaussianBlur(inv, (0, 0), 8)
        sk = cv2.divide(g, 255 - bl, scale=256)
        dark = g < 110; ar = _tex("arsir", *g.shape) > 0.5; sk = sk.copy(); sk[dark & ar] = (sk[dark & ar] * 0.55).astype(np.uint8)
        out = cv2.cvtColor(sk, cv2.COLOR_GRAY2BGR); return _mul(out, _tex("kertas", *g.shape, seed + 3))
    if gaya in ("komik", "manga"):
        p = _poster(cv2.bilateralFilter(im, 7, 50, 7), 4)
        e = _edges(im, 40, 120, 3)
        if gaya == "manga":
            g = _gray(p); ht = _halftone(g, 5); out = np.full_like(p, 250)
            out[g < 70] = 15; mid = (g >= 70) & (g < 190); out[mid & ht] = 20
            out[e] = 0; return out
        ht = _halftone(_gray(p), 7); p = p.copy(); mid = (_gray(p) < 170) & ht
        p[mid] = (p[mid] * 0.7).astype(np.uint8); p[e] = 10; return p
    if gaya == "storyboard":
        g = _gray(im); inv = 255 - g; bl = cv2.GaussianBlur(inv, (0, 0), 6); sk = cv2.divide(g, 255 - bl, scale=256)
        out = cv2.cvtColor(sk, cv2.COLOR_GRAY2BGR); out = _mul(out, _tex("kertas", *g.shape, seed + 4))
        h, w = g.shape; cv2.rectangle(out, (18, 70), (w - 18, h - 200), (60, 60, 60), 3)
        cv2.putText(out, f"SCENE {int(t // 4) + 1}", (24, 58), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (60, 60, 60), 2, cv2.LINE_AA)
        return out
    if gaya == "minimalis":
        p = cv2.medianBlur(_poster(im, 3), 15); hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV); hsv[..., 1] = (hsv[..., 1] * 0.45).astype(np.uint8)
        p = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR); white = np.full_like(p, 245); return cv2.addWeighted(p, 0.8, white, 0.2, 0)
    if gaya in ("vintage", "rubber_hose"):
        g = _gray(im).astype(np.float32); s = np.stack([g * 0.75, g * 0.92, g * 1.08], -1)
        s = np.clip(s * (0.92 + 0.08 * math.sin(n * 2.7)), 0, 255).astype(np.uint8)
        e = _edges(im, 40, 120, 2); s[e] = 20
        s = _grain(s, n, 14); s = _vignette(s, 0.8)
        rng = np.random.default_rng(n)
        for _ in range(2):  # scratches
            x = int(rng.integers(0, s.shape[1])); cv2.line(s, (x, 0), (x + int(rng.integers(-8, 8)), s.shape[0]), (225, 225, 225), 1)
        return s
    if gaya == "siluet":
        return _vignette(im, 0.4)
    if gaya == "wayang":
        out = cv2.GaussianBlur(im, (0, 0), 1.2); f = 0.9 + 0.1 * math.sin(n * 1.9) * math.sin(n * 0.7)
        out = np.clip(out.astype(np.float32) * f, 0, 255).astype(np.uint8)
        return _vignette(_mul(out, _tex("kertas", *im.shape[:2], seed + 5)), 0.9)
    if gaya == "pixel":
        h, w = im.shape[:2]; small = cv2.resize(im, (w // 9, h // 9), interpolation=cv2.INTER_AREA)
        small = _poster(small, 4); e = _edges(small, 60, 160, 1); small[e] = (small[e] * 0.35).astype(np.uint8)
        return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    if gaya == "retro":
        p = _poster(im, 6); b, g, r = cv2.split(p); r = np.roll(r, 2, 1); b = np.roll(b, -2, 1); p = cv2.merge([b, g, r])
        p[::3] = (p[::3] * 0.55).astype(np.uint8); return _vignette(p, 0.5)
    if gaya == "buku_anak":
        b = cv2.bilateralFilter(im, 9, 70, 9); white = np.full_like(b, 255); b = cv2.addWeighted(b, 0.8, white, 0.2, 0)
        h, w = im.shape[:2]; rng = np.random.default_rng(seed + 6)
        streak = cv2.resize(rng.standard_normal((h // 2, w // 14)).astype(np.float32), (w, h))   # diagonal-ish crayon strokes
        M = cv2.getRotationMatrix2D((w / 2, h / 2), 35, 1.3); streak = cv2.warpAffine(streak, M, (w, h), borderMode=cv2.BORDER_REFLECT)
        crayon = np.clip(b.astype(np.float32) * (1 + 0.12 * streak[..., None]), 0, 255).astype(np.uint8)
        e = _edges(im, 40, 120, 2); crayon[e] = (crayon[e] * 0.45).astype(np.uint8)
        return _mul(crayon, _tex("kertas", *im.shape[:2], seed + 7))
    if gaya == "lukisan_minyak":
        try: out = cv2.xphoto.oilPainting(im, 9, 1)
        except Exception: out = cv2.stylization(im, sigma_s=60, sigma_r=0.45)
        h, w = im.shape[:2]; rng = np.random.default_rng(seed + 8)
        br = cv2.resize(rng.standard_normal((h // 3, w // 10)).astype(np.float32), (w, h)); br = cv2.GaussianBlur(br, (0, 0), 1.2)
        emb = cv2.Sobel(br, cv2.CV_32F, 1, 1, ksize=3)                                   # impasto brush relief
        out = np.clip(out.astype(np.float32) * (1 + 0.10 * br[..., None]) + 18 * emb[..., None], 0, 255).astype(np.uint8)
        hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV); hsv[..., 1] = np.clip(hsv[..., 1] * 1.25, 0, 255).astype(np.uint8)
        return _vignette(cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR), 0.4)
    if gaya == "pastel":
        b = cv2.GaussianBlur(_poster(im, 5), (0, 0), 2.5); white = np.full_like(b, (250, 240, 255)); b = cv2.addWeighted(b, 0.62, white, 0.38, 0)
        e = _edges(im, 40, 120, 2); b[e] = (b[e] * 0.8).astype(np.uint8)
        return _mul(_grain(b, n // 2, 5), _tex("kertas", *im.shape[:2], seed + 13))
    if gaya == "kapur":
        g = _gray(im); e = cv2.Canny(g, 40, 120); e = cv2.dilate(e, np.ones((2, 2), np.uint8))
        n2 = _tex("noise", *g.shape, seed + 9); chalk = (e > 0) & (n2 > -0.6)
        fill = cv2.addWeighted(im, 0.55, np.full_like(im, (60, 75, 55)), 0.45, 0)
        out = fill.copy(); out[chalk] = (235, 240, 240); return _grain(out, n // 3, 6)
    if gaya == "tinta":
        g = _gray(cv2.bilateralFilter(im, 9, 60, 9)).astype(np.float32)
        wash = cv2.GaussianBlur(g, (0, 0), 2.5); e = cv2.Canny(g.astype(np.uint8), 40, 110) > 0
        out = np.clip(255 - (255 - wash) * 1.1, 0, 255); out[e] = 20
        out = cv2.cvtColor(out.astype(np.uint8), cv2.COLOR_GRAY2BGR); out = _mul(out, _tex("kertas", *g.shape, seed + 10))
        cv2.rectangle(out, (out.shape[1] - 70, 40), (out.shape[1] - 30, 80), (40, 40, 200), -1)   # red seal
        return out
    if gaya == "cel":
        p = _poster(im, 3); e = _edges(im, 40, 120, 2); p = p.copy(); p[e] = 15; return p
    if gaya in ("parallax", "dua_setengah_d"):
        if gaya == "dua_setengah_d":
            sh = cv2.GaussianBlur(im, (0, 0), 1.0); return cv2.addWeighted(im, 1.2, sh, -0.2, 0)
        return im
    if gaya == "lofi":
        b = cv2.GaussianBlur(im, (0, 0), 0.8); hsv = cv2.cvtColor(b, cv2.COLOR_BGR2HSV); hsv[..., 1] = (hsv[..., 1] * 0.7).astype(np.uint8)
        b = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR); warm = np.full_like(b, (120, 160, 220)); b = cv2.addWeighted(b, 0.9, warm, 0.1, 0)
        sh = int(2 * math.sin(n * 0.37)); b = np.roll(b, sh, 1); return _vignette(_grain(b, n, 9), 0.45)
    if gaya == "dark_fantasy":
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); hsv[..., 1] = (hsv[..., 1] * 0.55).astype(np.uint8); hsv[..., 2] = (hsv[..., 2] * 0.8).astype(np.uint8)
        b = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR); h, w = b.shape[:2]
        fog = cv2.resize(_tex("noise", h // 16, w // 16, seed + 11), (w, h)); fog = cv2.GaussianBlur(fog, (0, 0), 20)
        shift = int(t * 12) % w; fog = np.roll(fog, shift, 1)
        b = np.clip(b.astype(np.float32) + 22 * np.clip(fog, 0, None)[..., None] * np.array([1.0, 0.9, 0.8]), 0, 255).astype(np.uint8)
        rng = np.random.default_rng(int(t * 8))
        for _ in range(14):  # embers
            x, y = int(rng.integers(0, w)), int((h - (t * 60 + rng.integers(0, h)) % h)); cv2.circle(b, (x, y), 2, (60, 140, 255), -1)
        return _vignette(b, 0.9)
    return im


def held_fps(gaya):
    return (GAYA.get(gaya) or (None, None, None, None))[3]
