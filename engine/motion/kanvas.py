"""Shared drawing helpers: colors, fonts, easing (per 'gerak' style), illustration paint (per 'ilustrasi' style)."""
import zlib, json
import math, random
import cairocffi as cairo

W, H, FPS = 1080, 1920, 30
# platform UI safe area (TikTok / Reels / Shorts): keep important things inside
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT = 190, H - 400, W - 150
CAP_Y = 1430  # caption baseline
SINEMA = True  # cinematic look for every video (lit atmosphere, big shaded illustrations, clean captions)


def hexrgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lum(c): return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))


class Gaya:
    """Resolved style for one video."""

    def __init__(self, kartu, cfg):
        from engine import gaya as G
        self.k = kartu
        p = G.get("palet", kartu["palet"]); f = G.get("font", kartu["font"])
        self.bg, self.ink, self.acc, self.acc2, self.dim, self.panel = (hexrgb(p[x]) for x in ("bg", "ink", "acc", "acc2", "dim", "panel"))
        self.bg2 = hexrgb(p.get("bg2") or p["panel"]); self.atmos = p.get("atmos", "studio")
        self.sinema = SINEMA
        self.dark = lum(self.bg) < 0.45
        # accent must read on the background; fall back to ink if contrast is poor
        if abs(lum(self.acc) - lum(self.bg)) < 0.18: self.acc = self.ink
        if sum(abs(self.acc[i] - self.ink[i]) for i in range(3)) < 0.3 and abs(lum(self.acc2) - lum(self.bg)) > 0.25:
            self.acc = self.acc2   # highlight must differ from body text
        self.on_acc = (0.07, 0.07, 0.08) if lum(self.acc) > 0.5 else (1, 1, 1)
        self.ftitle, self.fbody, self.upper = f["title"], f["body"], f.get("upper", True)
        self.gerak = kartu["gerak"]; self.ilu = kartu["ilustrasi"]
        self.outline = mix(self.bg, (0, 0, 0), 0.75) if not self.dark else (0.05, 0.05, 0.06)
        self.seed = zlib.crc32(json.dumps(kartu, sort_keys=True).encode()) % 10000
        gg = kartu.get("gaya_gambar")
        self.siluet = gg in ("siluet", "wayang"); self.rubber = gg == "rubber_hose"
        self.siluet_col = (0.06, 0.05, 0.05) if gg == "siluet" else (0.16, 0.09, 0.05)

    # ---------------------------------------------------------------- easing by motion style
    def masuk(self, x):
        """0..1 entrance progress -> scale/alpha factor."""
        x = clamp(x)
        if self.gerak == "memantul":
            c1 = 2.2; c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
        if self.gerak == "tegas": return 1 - (1 - x) ** 4
        if self.gerak == "halus": return x * x * (3 - 2 * x)
        return 1 - (1 - x) ** 3

    def durasi_masuk(self):
        return {"memantul": 0.38, "tegas": 0.18, "halus": 0.6, "ketik": 0.5, "glitch": 0.25}.get(self.gerak, 0.3)

    def T(self, s):
        return s.upper() if self.upper else s


def ease(x): x = clamp(x); return 1 - (1 - x) ** 3
def ease_io(x): x = clamp(x); return x * x * (3 - 2 * x)


def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def font(c, fam, size, bold=True):
    c.select_font_face(fam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def lebar(c, s): return c.text_extents(s)[4]


def fit_size(c, fam, s, size, maxw, bold=True, minsize=34):
    while size > minsize:
        font(c, fam, size, bold)
        if lebar(c, s) <= maxw: break
        size -= 4
    return size


def wrap(c, fam, s, size, maxw, bold=True, max_lines=3):
    """Word-wrap, shrinking until it fits in max_lines."""
    while True:
        font(c, fam, size, bold)
        words, lines, cur = s.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if lebar(c, t) <= maxw or not cur: cur = t
            else: lines.append(cur); cur = w
        if cur: lines.append(cur)
        if len(lines) <= max_lines or size <= 36: return lines, size
        size -= 6


SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _runs(s):
    out = []
    for ch in s:
        sup = ch in "⁰¹²³⁴⁵⁶⁷⁸⁹"
        if out and out[-1][1] == sup: out[-1][0] += ch.translate(SUP)
        else: out.append([ch.translate(SUP), sup])
    return out


def _teks_sup(c, g, s, x, y, size, col, fam, anchor, bold, alpha, scale):
    runs = _runs(s); ws = []
    for r, sup in runs:
        font(c, fam, size * (0.55 if sup else 1), bold); ws.append(c.text_extents(r)[4])
    tot = sum(ws); ox = {"c": -tot / 2, "l": 0, "r": -tot}[anchor]
    c.save(); c.translate(x, y); c.scale(scale, scale); xx = ox
    for (r, sup), w in zip(runs, ws):
        font(c, fam, size * (0.55 if sup else 1), bold); c.move_to(xx, -size * 0.42 if sup else 0)
        c.set_source_rgba(*col, alpha); c.show_text(r); xx += w
    c.restore(); return tot


def teks(c, g, s, x, y, size, col, fam=None, anchor="c", bold=True, alpha=1.0, scale=1.0, rot=0.0, shadow=False, maxw=None):
    if alpha <= 0.01 or scale <= 0.01 or not s: return 0
    fam = fam or g.ftitle
    if any(ch in "⁰¹²³⁴⁵⁶⁷⁸⁹" for ch in s):
        return _teks_sup(c, g, s, x, y, size, col, fam, anchor, bold, alpha, scale)
    if maxw: size = fit_size(c, fam, s, size, maxw, bold)
    font(c, fam, size, bold)
    xb, yb, w, h, xa, ya = c.text_extents(s)
    ox = {"c": -(w / 2 + xb), "l": -xb, "r": -(w + xb)}[anchor]
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(scale, scale)
    if shadow or getattr(g, "sinema", False):
        k = max(2, size * 0.045)
        c.move_to(ox + k * 0.4, k * 1.4); c.set_source_rgba(0, 0, 0, 0.35 * alpha); c.show_text(s)
    if g.ilu == "neon" and col != g.dim:
        c.move_to(ox, 0); c.text_path(s); c.set_source_rgba(*col, 0.25 * alpha); c.set_line_width(14); c.stroke()
    c.move_to(ox, 0); c.set_source_rgba(*col, alpha); c.show_text(s)
    c.restore()
    return w


def ketik_potong(s, p):
    """typewriter reveal of a string at progress p."""
    n = int(round(len(s) * clamp(p)))
    return s[:n]


def masuk_teks(c, g, s, x, y, size, col, t, t0, **kw):
    """Text that enters according to the motion style."""
    if t < t0: return 0
    d = g.durasi_masuk(); p = clamp((t - t0) / d)
    if g.gerak == "ketik":
        s2 = ketik_potong(s, (t - t0) / max(0.25, 0.035 * len(s)))
        return teks(c, g, s2, x, y, size, col, **kw) if s2 else 0
    if g.gerak == "glitch" and p < 1:
        r = random.Random(int(t * 60))
        dx = (r.random() - 0.5) * 30 * (1 - p)
        teks(c, g, s, x + dx - 6, y, size, g.acc2, alpha=0.6 * (1 - p), **{k: v for k, v in kw.items() if k != "alpha"})
        return teks(c, g, s, x + dx, y, size, col, **kw)
    if g.gerak == "halus":
        return teks(c, g, s, x, y + 30 * (1 - g.masuk(p)), size, col, alpha=g.masuk(p) * kw.pop("alpha", 1.0), **kw)
    sc = 0.55 + 0.45 * g.masuk(p)
    return teks(c, g, s, x, y, size, col, alpha=min(1.0, p * 2.5) * kw.pop("alpha", 1.0), scale=sc * kw.pop("scale", 1.0), **kw)


def prog_masuk(g, t, t0):
    if t < t0: return 0.0
    return clamp((t - t0) / g.durasi_masuk())


# ---------------------------------------------------------------- illustration paint
def isi(c, g, col, alpha=1.0, garis=None):
    """Fill current path in the account's illustration style."""
    if getattr(g, "siluet", False):
        c.set_source_rgba(*g.siluet_col, alpha); c.fill(); return
    if g.ilu == "neon":
        c.set_source_rgba(*mix(g.bg, col, 0.18), alpha); c.fill_preserve()
        c.set_source_rgba(*col, 0.35 * alpha); c.set_line_width(14); c.stroke_preserve()
        c.set_source_rgba(*col, alpha); c.set_line_width(4); c.stroke(); return
    if g.ilu == "bayangan":
        c.save(); path = c.copy_path(); c.translate(8, 10); c.new_path(); c.append_path(path)
        c.set_source_rgba(0, 0, 0, 0.18 * alpha); c.fill(); c.restore(); c.new_path(); c.append_path(path)
    c.set_source_rgba(*col, alpha)
    if g.ilu in ("garis_tepi", "doodle"):
        c.fill_preserve(); c.set_source_rgba(*(garis or g.outline), alpha)
        c.set_line_width(6 if g.ilu == "garis_tepi" else 4); c.set_line_join(1); c.stroke()
    else:
        c.fill()


def garis(c, g, col, w, alpha=1.0):
    """Stroke current path in illustration style."""
    if getattr(g, "siluet", False): col = g.siluet_col
    c.set_line_cap(1); c.set_line_join(1)
    if g.ilu == "neon":
        c.set_source_rgba(*col, 0.3 * alpha); c.set_line_width(w * 2.6); c.stroke_preserve()
    if g.ilu == "doodle":
        path = c.copy_path(); c.set_source_rgba(*col, alpha); c.set_line_width(w * 0.8); c.stroke()
        c.save(); c.translate(2.5, -2); c.append_path(path); c.set_source_rgba(*col, 0.5 * alpha); c.set_line_width(w * 0.5); c.stroke(); c.restore()
        return
    c.set_source_rgba(*col, alpha); c.set_line_width(w); c.stroke()
