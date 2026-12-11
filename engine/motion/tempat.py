"""Illustrated places drawn in code (no images): rooms, cafe, office, class, kitchen, city, park, nature, beach, living room,
notebook. Colours come from the video's palette, so the same place looks different in every style card.
Each place keeps the middle fairly calm so the foreground reads; floor/ground sits at y = LANTAI."""
import math, random
import cairocffi as cairo
from .kanvas import W, H, mix, rrect

LANTAI = 1300
TEMPAT = ["kamar", "kafe", "kantor", "kelas", "dapur", "kota", "taman", "alam", "pantai", "ruang_tamu", "buku_catatan", "jalan_malam"]


def _rect(c, x, y, w, h, col, a=1.0):
    c.set_source_rgba(*col, a); c.rectangle(x, y, w, h); c.fill()


def _rr(c, x, y, w, h, r, col, a=1.0):
    rrect(c, x, y, w, h, r); c.set_source_rgba(*col, a); c.fill()


def _circle(c, x, y, r, col, a=1.0):
    c.new_path(); c.arc(x, y, r, 0, 2 * math.pi); c.set_source_rgba(*col, a); c.fill()


def _tanaman(c, x, y, s, daun, pot):
    _rr(c, x - 40 * s, y - 70 * s, 80 * s, 70 * s, 10 * s, pot)
    for i, a in enumerate((-0.9, -0.4, 0.0, 0.45, 0.9)):
        c.save(); c.translate(x, y - 70 * s); c.rotate(a); c.scale(0.45, 1)
        c.new_path(); c.arc(0, -70 * s, 55 * s, 0, 2 * math.pi); c.set_source_rgb(*mix(daun, (0, 0, 0), 0.12 * (i % 2))); c.fill(); c.restore()


def _jendela(c, x, y, w, h, langit, bingkai, malam):
    _rr(c, x - 14, y - 14, w + 28, h + 28, 8, bingkai)
    g = cairo.LinearGradient(0, y, 0, y + h)
    if malam: g.add_color_stop_rgb(0, 0.06, 0.08, 0.18); g.add_color_stop_rgb(1, 0.18, 0.16, 0.32)
    else: g.add_color_stop_rgb(0, *mix(langit, (1, 1, 1), 0.3)); g.add_color_stop_rgb(1, *mix(langit, (1, 1, 1), 0.7))
    c.set_source(g); c.rectangle(x, y, w, h); c.fill()
    if malam: _circle(c, x + w * 0.7, y + h * 0.3, 26, (1, 0.95, 0.75))
    else:
        for (dx, dy, r) in ((0.3, 0.35, 34), (0.42, 0.3, 42), (0.55, 0.36, 30)): _circle(c, x + w * dx, y + h * dy, r, (1, 1, 1), 0.85)
    _rect(c, x + w / 2 - 6, y, 12, h, bingkai); _rect(c, x, y + h / 2 - 6, w, 12, bingkai)


def _lampu_gantung(c, x, y, col, dark):
    c.set_source_rgb(*mix(col, (0, 0, 0), 0.5)); c.set_line_width(4); c.move_to(x, 0); c.line_to(x, y); c.stroke()
    c.new_path(); c.move_to(x - 55, y + 50); c.line_to(x - 25, y); c.line_to(x + 25, y); c.line_to(x + 55, y + 50); c.close_path(); c.set_source_rgb(*col); c.fill()
    g = cairo.RadialGradient(x, y + 60, 10, x, y + 60, 340); g.add_color_stop_rgba(0, 1, 0.9, 0.6, 0.35 if dark else 0.18); g.add_color_stop_rgba(1, 1, 0.9, 0.6, 0)
    c.set_source(g); c.paint()


def gambar(g, kind, seed=0):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
    r = random.Random(seed)
    dark = g.dark
    dinding = mix(g.bg, g.panel, 0.5); dinding2 = mix(dinding, (0, 0, 0) if not dark else (1, 1, 1), 0.06)
    lantai = mix(g.bg, g.acc2, 0.35) if kind not in ("kota", "jalan_malam") else mix(g.bg, (0.2, 0.2, 0.22), 0.6)
    kayu = mix((0.55, 0.38, 0.24), g.bg, 0.35); daun = mix((0.30, 0.62, 0.36), g.acc2, 0.15)
    langit = mix((0.55, 0.75, 0.95), g.acc2, 0.25)
    c.set_source_rgb(*dinding); c.paint()
    if kind == "kamar":
        for x in range(0, W, 120): _rect(c, x, 0, 60, LANTAI, dinding2)
        _jendela(c, 120, 260, 340, 380, langit, kayu, dark)
        _rect(c, 640, 330, 330, 18, kayu)
        for i in range(6): _rr(c, 660 + i * 46, 230 + (i % 2) * 18, 36, 100 - (i % 2) * 18, 4, [g.acc, g.acc2, g.panel][i % 3])
        _rr(c, 700, 470, 200, 150, 10, mix(g.panel, g.ink, 0.15)); _rr(c, 715, 485, 170, 120, 6, mix(g.acc2, (1, 1, 1), 0.4))
        _rect(c, 0, LANTAI, W, H - LANTAI, lantai)
        for x in range(0, W, 150): _rect(c, x, LANTAI, 4, H - LANTAI, mix(lantai, (0, 0, 0), 0.15))
        c.save(); c.translate(W / 2, LANTAI + 60); c.scale(1, 0.18); _circle(c, 0, 0, 420, g.acc, 0.35); c.restore()
    elif kind == "kafe":
        _rr(c, 90, 180, 420, 300, 14, mix((0.12, 0.12, 0.13), g.bg, 0.2))
        c.set_source_rgba(1, 1, 1, 0.75); c.select_font_face("DejaVu Sans", 0, 1); c.set_font_size(38); c.move_to(130, 240); c.show_text("MENU")
        for i in range(5): _rect(c, 130, 270 + i * 38, 200 + r.random() * 120, 10, (1, 1, 1), 0.4)
        for x in (300, 760): _lampu_gantung(c, x, 200, g.acc, dark)
        _rect(c, 0, LANTAI - 180, W, 40, kayu); _rect(c, 0, LANTAI - 140, W, H, mix(kayu, (0, 0, 0), 0.25))
        _tanaman(c, 120, LANTAI - 180, 1.0, daun, g.acc2); _tanaman(c, 960, LANTAI - 180, 0.8, daun, g.panel)
        for x in (620, 700): _rr(c, x, LANTAI - 250, 50, 70, 8, (0.96, 0.95, 0.92))
    elif kind == "kantor":
        for i in range(3):
            for j in range(2):
                x, y = 80 + i * 320, 180 + j * 330
                _rr(c, x, y, 280, 300, 6, mix(g.ink, g.bg, 0.6))
                c.save(); c.rectangle(x + 10, y + 10, 260, 280); c.clip()
                _rect(c, x + 10, y + 10, 260, 280, mix(langit, (0, 0, 0), 0.45) if dark else langit)
                for k in range(5):
                    bx = x + 10 + k * 56 + r.random() * 10; bh = 60 + r.random() * 160
                    _rect(c, bx, y + 290 - bh, 46, bh, mix(g.bg, (0.3, 0.35, 0.45), 0.6))
                c.restore()
        _rect(c, 0, LANTAI - 120, W, 30, mix(g.panel, (1, 1, 1), 0.2)); _rect(c, 0, LANTAI - 90, W, H, mix(g.bg, g.panel, 0.8))
        _rr(c, 760, LANTAI - 330, 230, 150, 10, (0.15, 0.15, 0.17)); _rr(c, 772, LANTAI - 318, 206, 122, 6, mix(g.acc2, (1, 1, 1), 0.3)); _rect(c, 860, LANTAI - 180, 30, 60, (0.2, 0.2, 0.22))
        _tanaman(c, 110, LANTAI - 120, 0.9, daun, g.acc)
    elif kind == "kelas":
        _rr(c, 70, 170, 940, 470, 12, kayu); _rr(c, 90, 190, 900, 430, 8, mix((0.15, 0.3, 0.22), g.bg, 0.25))
        c.set_source_rgba(1, 1, 1, 0.35); c.set_line_width(5)
        for i in range(4): c.move_to(140, 260 + i * 80); c.line_to(140 + 300 + r.random() * 400, 260 + i * 80); c.stroke()
        _circle(c, 960, 110, 50, (0.97, 0.97, 0.95)); c.set_source_rgb(0.2, 0.2, 0.2); c.set_line_width(5); c.move_to(960, 110); c.line_to(960, 80); c.move_to(960, 110); c.line_to(985, 115); c.stroke()
        _rect(c, 0, LANTAI, W, H, lantai)
        for x in (40, 820): _rr(c, x, LANTAI - 140, 230, 30, 6, kayu); _rect(c, x + 20, LANTAI - 110, 16, 110, kayu); _rect(c, x + 194, LANTAI - 110, 16, 110, kayu)
    elif kind == "dapur":
        t = mix(dinding, (1, 1, 1), 0.15) if not dark else mix(dinding, (1, 1, 1), 0.06)
        for y in range(600, LANTAI - 200, 70):
            for x in range(0, W, 70): _rect(c, x + 3, y + 3, 64, 64, t)
        for i in range(4): _rr(c, 40 + i * 255, 120, 235, 330, 10, mix(g.panel, g.acc2, 0.3)); _circle(c, 40 + i * 255 + 200, 430, 8, g.ink, 0.5)
        _rect(c, 0, LANTAI - 200, W, 30, mix(g.ink, g.bg, 0.5)); _rect(c, 0, LANTAI - 170, W, H, mix(g.panel, g.acc2, 0.4))
        _rr(c, 760, LANTAI - 300, 150, 100, 20, (0.3, 0.3, 0.33)); _rect(c, 900, LANTAI - 270, 70, 14, (0.3, 0.3, 0.33))
    elif kind in ("kota", "jalan_malam"):
        malam = kind == "jalan_malam" or dark
        gr = cairo.LinearGradient(0, 0, 0, LANTAI)
        if malam: gr.add_color_stop_rgb(0, 0.05, 0.06, 0.15); gr.add_color_stop_rgb(1, *mix((0.3, 0.2, 0.4), g.acc, 0.2))
        else: gr.add_color_stop_rgb(0, *langit); gr.add_color_stop_rgb(1, *mix(langit, (1, 0.9, 0.8), 0.6))
        c.set_source(gr); c.paint()
        if malam:
            for _ in range(60): _circle(c, r.random() * W, r.random() * 500, r.uniform(1, 3), (1, 1, 1), 0.7)
        x = -20
        while x < W:
            bw = r.randint(120, 220); bh = r.randint(300, 760); col = mix(g.bg, (0.25, 0.28, 0.35) if malam else (0.55, 0.6, 0.7), 0.6)
            _rect(c, x, LANTAI - bh, bw, bh, col)
            for wy in range(LANTAI - bh + 30, LANTAI - 40, 60):
                for wx in range(x + 18, x + bw - 30, 46):
                    if r.random() < 0.6: _rect(c, wx, wy, 26, 34, (1, 0.85, 0.45) if malam else (0.85, 0.92, 1.0), 0.9 if malam else 0.6)
            x += bw + r.randint(6, 30)
        _rect(c, 0, LANTAI, W, H, (0.2, 0.2, 0.22));
        for x in range(0, W, 160): _rect(c, x + 30, LANTAI + 120, 90, 14, (0.95, 0.85, 0.3))
    elif kind == "taman":
        gr = cairo.LinearGradient(0, 0, 0, LANTAI); gr.add_color_stop_rgb(0, *langit); gr.add_color_stop_rgb(1, *mix(langit, (1, 1, 1), 0.6)); c.set_source(gr); c.paint()
        for (x, y, k) in ((200, 220, 1), (760, 160, 1.3), (520, 320, 0.8)):
            for dx, rr in ((-50, 40), (0, 58), (55, 42)): _circle(c, x + dx * k, y, rr * k, (1, 1, 1), 0.9)
        for x in (120, 930):
            _rect(c, x - 18, LANTAI - 380, 36, 380, kayu)
            for dx, dy, rr in ((-70, -400, 110), (60, -420, 120), (0, -520, 120)): _circle(c, x + dx, LANTAI + dy, rr, daun)
        _rect(c, 0, LANTAI - 40, W, H, mix(daun, (1, 1, 0.6), 0.25))
        c.save(); c.translate(W / 2, H); c.scale(1, 0.5); _circle(c, 0, 0, 380, mix(kayu, (1, 1, 1), 0.4)); c.restore()
    elif kind == "alam":
        gr = cairo.LinearGradient(0, 0, 0, LANTAI); gr.add_color_stop_rgb(0, *mix(langit, g.acc, 0.2)); gr.add_color_stop_rgb(1, *mix(langit, (1, 0.85, 0.7), 0.7)); c.set_source(gr); c.paint()
        _circle(c, 760, 380, 110, mix((1, 0.85, 0.4), g.acc, 0.3))
        for i, (base, amp, col) in enumerate(((900, 300, 0.25), (1050, 260, 0.45), (1180, 200, 0.65))):
            c.new_path(); c.move_to(0, H)
            for x in range(0, W + 40, 40):
                c.line_to(x, base - amp * abs(math.sin(x / 260 + i * 1.7 + seed)))
            c.line_to(W, H); c.close_path(); c.set_source_rgb(*mix(mix(g.bg, daun, 0.6), (0, 0, 0), col * 0.5)); c.fill()
        _rect(c, 0, LANTAI - 20, W, H, mix(daun, (0, 0, 0), 0.2))
    elif kind == "pantai":
        gr = cairo.LinearGradient(0, 0, 0, 800); gr.add_color_stop_rgb(0, *langit); gr.add_color_stop_rgb(1, *mix(langit, (1, 0.9, 0.75), 0.7)); c.set_source(gr); c.paint()
        _circle(c, 280, 330, 90, (1, 0.9, 0.55))
        _rect(c, 0, 800, W, 500, mix((0.2, 0.55, 0.8), g.acc2, 0.2))
        c.set_source_rgba(1, 1, 1, 0.5); c.set_line_width(5)
        for y in range(850, 1250, 70):
            c.new_path()
            for x in range(0, W + 20, 20): c.line_to(x, y + 8 * math.sin(x / 40 + y))
            c.stroke()
        c.new_path(); c.move_to(0, LANTAI - 60); c.curve_to(300, LANTAI - 100, 700, LANTAI - 20, W, LANTAI - 70); c.line_to(W, H); c.line_to(0, H); c.close_path()
        c.set_source_rgb(*mix((0.93, 0.83, 0.6), g.bg, 0.2)); c.fill()
        c.save(); c.translate(950, LANTAI - 60); c.rotate(-0.15); _rect(c, -14, -520, 28, 520, kayu)
        for a in range(6): c.save(); c.translate(0, -520); c.rotate(a * 1.05); c.scale(1, 0.3); _circle(c, 120, 0, 120, daun); c.restore()
        c.restore()
    elif kind == "ruang_tamu":
        for y in range(0, LANTAI, 90): _rect(c, 0, y, W, 3, dinding2)
        _rr(c, 390, 220, 300, 220, 8, kayu); _rr(c, 405, 235, 270, 190, 4, mix(g.acc2, (1, 1, 1), 0.3))
        c.set_source_rgb(*mix(g.ink, g.bg, 0.5)); c.set_line_width(4); c.move_to(900, LANTAI - 560); c.line_to(900, LANTAI - 140); c.stroke()
        c.new_path(); c.move_to(840, LANTAI - 560); c.line_to(960, LANTAI - 560); c.line_to(930, LANTAI - 640); c.line_to(870, LANTAI - 640); c.close_path(); c.set_source_rgb(*g.acc); c.fill()
        sofa = mix(g.acc2, g.bg, 0.25)
        _rr(c, 60, LANTAI - 430, 760, 200, 40, mix(sofa, (0, 0, 0), 0.15)); _rr(c, 40, LANTAI - 260, 800, 140, 30, sofa)
        _rr(c, 20, LANTAI - 330, 90, 210, 30, mix(sofa, (0, 0, 0), 0.1)); _rr(c, 770, LANTAI - 330, 90, 210, 30, mix(sofa, (0, 0, 0), 0.1))
        _rect(c, 0, LANTAI - 120, W, H, lantai)
    elif kind == "buku_catatan":
        c.set_source_rgb(*mix(g.bg, (1, 1, 1), 0.85 if not dark else 0.1)); c.paint()
        lc = mix((0.4, 0.6, 0.9), g.bg, 0.4)
        for y in range(200, H, 58): _rect(c, 0, y, W, 2, lc, 0.6)
        _rect(c, 130, 0, 3, H, (0.9, 0.35, 0.35), 0.7)
        for y in range(180, H, 330): _circle(c, 55, y, 18, mix(g.bg, (0, 0, 0), 0.25))
    # push the place back so foreground pops
    c.set_source_rgba(*g.bg, 0.45 if kind != "buku_catatan" else 0.0); c.paint()
    # calm band behind the title zone so titles stay readable on bright skies/walls
    gr = cairo.LinearGradient(0, 0, 0, 900)
    gr.add_color_stop_rgba(0, *g.bg, 0.0 if kind == "buku_catatan" else 0.55); gr.add_color_stop_rgba(0.6, *g.bg, 0.35 if kind != "buku_catatan" else 0); gr.add_color_stop_rgba(1, *g.bg, 0)
    c.set_source(gr); c.paint()
    return s
