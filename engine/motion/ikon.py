"""Simple original icons drawn with shapes. ikon(c, g, name, x, y, size) centred at x,y; size ~ width in px."""
import math
from .kanvas import isi, garis, mix, rrect

def _c(c, x, y, r): c.new_path(); c.arc(x, y, r, 0, 2 * math.pi)


def ikon(c, g, name, x, y, size=180, col=None, t=0.0, teks=None):
    col = col or g.acc; k = size / 200.0
    c.save(); c.translate(x, y); c.scale(k, k)
    light = mix(col, (1, 1, 1), 0.65); dark = mix(col, (0, 0, 0), 0.35); white = (0.97, 0.96, 0.94)
    n = name
    if n == "jam":
        _c(c, 0, 0, 90); isi(c, g, white); _c(c, 0, 0, 90); garis(c, g, col, 12)
        a = t * 2; c.move_to(0, 0); c.line_to(55 * math.sin(a), -55 * math.cos(a)); garis(c, g, g.ink, 9)
        c.move_to(0, 0); c.line_to(0, -40); garis(c, g, g.ink, 11)
    elif n == "kalender":
        rrect(c, -85, -80, 170, 165, 18); isi(c, g, white); rrect(c, -85, -80, 170, 50, 18); isi(c, g, col)
        if teks:
            c.select_font_face(g.ftitle, 0, 1); c.set_font_size(72 if len(teks) < 4 else 52); e = c.text_extents(teks)
            c.move_to(-e[2] / 2 - e[0], 60); c.set_source_rgb(*g.outline); c.show_text(teks)
    elif n == "uang":
        for i, dy in enumerate((20, 0, -20)):
            rrect(c, -95, -55 + dy, 190, 100, 10); isi(c, g, (0.45, 0.75, 0.5) if i % 2 == 0 else (0.38, 0.68, 0.45))
        _c(c, 0, -25, 26); isi(c, g, (0.3, 0.55, 0.35))
    elif n == "koin":
        for i, dy in enumerate((40, 15, -10)):
            c.save(); c.translate(0, dy); c.scale(1, 0.4); _c(c, 0, 0, 80); c.restore(); isi(c, g, (0.98, 0.78, 0.22) if i < 2 else (1, 0.85, 0.35))
        _c(c, 0, -40, 70); isi(c, g, (1, 0.84, 0.3))
    elif n == "dompet":
        rrect(c, -95, -60, 190, 130, 22); isi(c, g, dark); rrect(c, 30, -20, 75, 50, 14); isi(c, g, col); _c(c, 60, 5, 9); isi(c, g, white)
    elif n == "hati":
        c.new_path(); c.move_to(0, 75); c.curve_to(-130, -10, -60, -110, 0, -45); c.curve_to(60, -110, 130, -10, 0, 75); isi(c, g, col)
    elif n == "bintang":
        c.new_path()
        for i in range(10):
            r = 92 if i % 2 == 0 else 40; a = -math.pi / 2 + i * math.pi / 5
            (c.move_to if i == 0 else c.line_to)(r * math.cos(a), r * math.sin(a))
        c.close_path(); isi(c, g, (1, 0.8, 0.2))
    elif n == "centang":
        _c(c, 0, 0, 90); isi(c, g, (0.25, 0.7, 0.4)); c.move_to(-40, 0); c.line_to(-10, 32); c.line_to(45, -30); garis(c, g, white, 18)
    elif n == "silang":
        _c(c, 0, 0, 90); isi(c, g, (0.88, 0.25, 0.25)); c.move_to(-35, -35); c.line_to(35, 35); c.move_to(35, -35); c.line_to(-35, 35); garis(c, g, white, 18)
    elif n == "hp":
        rrect(c, -55, -95, 110, 190, 18); isi(c, g, (0.12, 0.12, 0.14)); rrect(c, -44, -80, 88, 150, 8); isi(c, g, col)
    elif n == "rumah":
        c.new_path(); c.move_to(-95, -5); c.line_to(0, -90); c.line_to(95, -5); c.close_path(); isi(c, g, dark)
        rrect(c, -70, -10, 140, 100, 6); isi(c, g, white); rrect(c, -20, 30, 40, 60, 6); isi(c, g, col)
    elif n == "lampu":
        _c(c, 0, -20, 70); isi(c, g, (1, 0.85, 0.3)); rrect(c, -30, 45, 60, 40, 8); isi(c, g, (0.55, 0.55, 0.6))
        for i in range(5):
            a = -math.pi / 2 + (i - 2) * 0.5; c.move_to(95 * math.cos(a), -20 + 95 * math.sin(a)); c.line_to(120 * math.cos(a), -20 + 120 * math.sin(a))
            garis(c, g, (1, 0.8, 0.2), 9)
    elif n == "api":
        f = 1 + 0.06 * math.sin(t * 12)
        c.save(); c.scale(1, f); c.new_path(); c.move_to(0, -100); c.curve_to(70, -30, 80, 30, 0, 90); c.curve_to(-80, 30, -60, -40, 0, -100); c.restore()
        isi(c, g, (1, 0.45, 0.15)); c.new_path(); c.move_to(0, -20); c.curve_to(35, 20, 40, 50, 0, 85); c.curve_to(-40, 50, -30, 10, 0, -20); isi(c, g, (1, 0.8, 0.25))
    elif n == "bumi":
        _c(c, 0, 0, 90); isi(c, g, (0.3, 0.6, 0.9))
        for (dx, dy, r) in ((-30, -20, 30), (30, 25, 35), (40, -45, 15)): _c(c, dx, dy, r); isi(c, g, (0.4, 0.75, 0.45))
    elif n == "buku":
        rrect(c, -90, -70, 180, 140, 10); isi(c, g, col); rrect(c, -80, -60, 75, 120, 4); isi(c, g, white); rrect(c, 5, -60, 75, 120, 4); isi(c, g, white)
    elif n in ("naik", "turun"):
        c.move_to(-90, 80); c.line_to(90, 80); c.move_to(-90, 80); c.line_to(-90, -90); garis(c, g, g.dim, 6)
        pts = [(-70, 50), (-25, 20), (15, 35), (70, -60)] if n == "naik" else [(-70, -60), (-25, -10), (15, -25), (70, 55)]
        c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; garis(c, g, (0.25, 0.75, 0.4) if n == "naik" else (0.9, 0.3, 0.3), 14)
    elif n == "cangkir":
        c.new_path(); c.move_to(-60, -60); c.line_to(60, -60); c.line_to(48, 80); c.line_to(-48, 80); c.close_path(); isi(c, g, white)
        rrect(c, -68, -80, 136, 26, 10); isi(c, g, (0.45, 0.3, 0.2))
        for i in range(3):
            xx = -25 + i * 25; c.move_to(xx, -100); c.curve_to(xx + 12, -120, xx - 12, -135, xx, -155); garis(c, g, g.dim, 6, alpha=0.6)
    elif n == "makanan":
        c.new_path(); c.arc(0, 0, 95, 0, math.pi); c.close_path(); isi(c, g, white)
        for (dx, dy, r, cc) in ((-35, -10, 30, (0.95, 0.6, 0.2)), (10, -20, 34, (0.4, 0.7, 0.35)), (45, -5, 24, (0.9, 0.3, 0.25))): _c(c, dx, dy, r); isi(c, g, cc)
    elif n == "mobil":
        rrect(c, -100, -20, 200, 60, 20); isi(c, g, col); c.new_path(); c.move_to(-55, -20); c.line_to(-30, -65); c.line_to(35, -65); c.line_to(60, -20); c.close_path(); isi(c, g, col)
        for dx in (-55, 55): _c(c, dx, 45, 24); isi(c, g, (0.15, 0.15, 0.17))
    elif n == "pesawat":
        c.save(); c.rotate(-0.4); rrect(c, -100, -16, 200, 32, 16); isi(c, g, white)
        c.new_path(); c.move_to(-10, 0); c.line_to(-50, -80); c.line_to(-20, -80); c.line_to(40, 0); c.close_path(); isi(c, g, col)
        c.new_path(); c.move_to(-10, 0); c.line_to(-50, 80); c.line_to(-20, 80); c.line_to(40, 0); c.close_path(); isi(c, g, col); c.restore()
    elif n == "otak":
        for (dx, dy, r) in ((-35, -25, 45), (25, -35, 45), (45, 15, 40), (-40, 25, 40), (0, 20, 45)): _c(c, dx, dy, r); isi(c, g, (0.98, 0.62, 0.7))
    elif n == "peringatan":
        c.new_path(); c.move_to(0, -95); c.line_to(100, 80); c.line_to(-100, 80); c.close_path(); isi(c, g, (1, 0.78, 0.15))
        c.move_to(0, -30); c.line_to(0, 25); garis(c, g, (0.1, 0.1, 0.1), 16); _c(c, 0, 55, 9); c.set_source_rgb(0.1, 0.1, 0.1); c.fill()
    elif n == "hadiah":
        rrect(c, -85, -40, 170, 120, 10); isi(c, g, col); rrect(c, -95, -70, 190, 40, 8); isi(c, g, dark)
        c.set_source_rgb(*white); c.rectangle(-12, -70, 24, 150); c.fill()
    elif n == "keranjang":
        c.new_path(); c.move_to(-90, -40); c.line_to(90, -40); c.line_to(70, 60); c.line_to(-70, 60); c.close_path(); isi(c, g, col)
        for dx in (-45, 45): _c(c, dx, 80, 14); isi(c, g, g.ink)
        c.move_to(-110, -70); c.line_to(-90, -40); garis(c, g, g.ink, 10)
    elif n == "gembok":
        c.new_path(); c.arc(0, -30, 45, math.pi, 2 * math.pi); garis(c, g, g.dim, 18); rrect(c, -70, -30, 140, 110, 14); isi(c, g, col)
    elif n == "jam_pasir":
        c.new_path(); c.move_to(-60, -90); c.line_to(60, -90); c.line_to(0, 0); c.line_to(60, 90); c.line_to(-60, 90); c.line_to(0, 0); c.close_path(); isi(c, g, light)
        p = (t * 0.2) % 1; c.new_path(); c.move_to(-60 * (1 - p), 90 - 40 * p); c.line_to(60 * (1 - p), 90 - 40 * p); c.line_to(60, 90); c.line_to(-60, 90); c.close_path(); isi(c, g, col)
    elif n == "tetes":
        c.new_path(); c.move_to(0, -95); c.curve_to(70, 0, 60, 80, 0, 85); c.curve_to(-60, 80, -70, 0, 0, -95); isi(c, g, (0.35, 0.65, 0.95))
    elif n == "daun":
        c.new_path(); c.move_to(-80, 80); c.curve_to(-80, -40, 20, -100, 90, -90); c.curve_to(80, 0, 20, 80, -80, 80); isi(c, g, (0.35, 0.7, 0.4))
        c.move_to(-70, 70); c.line_to(60, -60); garis(c, g, (0.25, 0.5, 0.3), 6)
    elif n == "matahari":
        for i in range(10):
            a = i * math.pi / 5 + t * 0.5; c.move_to(70 * math.cos(a), 70 * math.sin(a)); c.line_to(100 * math.cos(a), 100 * math.sin(a)); garis(c, g, (1, 0.75, 0.2), 12)
        _c(c, 0, 0, 55); isi(c, g, (1, 0.8, 0.25))
    elif n == "bulan":
        _c(c, 0, 0, 85); isi(c, g, (1, 0.9, 0.55)); _c(c, 40, -25, 75); c.set_source_rgb(*g.bg); c.fill()
    elif n == "orang":
        for i, dx in enumerate((-60, 0, 60)):
            _c(c, dx, -40 + (10 if i != 1 else 0), 28); isi(c, g, mix(col, g.ink, 0.2 * i)); rrect(c, dx - 38, -5 + (10 if i != 1 else 0), 76, 90, 30); isi(c, g, mix(col, g.ink, 0.2 * i))
    elif n == "target":
        for r, cc in ((95, col), (65, white), (38, col), (14, white)): _c(c, 0, 0, r); isi(c, g, cc)
    elif n == "kunci":
        _c(c, -45, 0, 40); garis(c, g, (1, 0.8, 0.25), 16); c.move_to(-5, 0); c.line_to(90, 0); c.move_to(60, 0); c.line_to(60, 30); c.move_to(80, 0); c.line_to(80, 25); garis(c, g, (1, 0.8, 0.25), 16)
    elif n == "tanya":
        _c(c, 0, 0, 90); isi(c, g, col); c.select_font_face(g.ftitle, 0, 1); c.set_font_size(130); e = c.text_extents("?"); c.move_to(-e[2] / 2 - e[0], 48)
        c.set_source_rgb(*g.on_acc); c.show_text("?")
    else:  # fallback: soft badge with initial
        _c(c, 0, 0, 90); isi(c, g, col)
        if teks:
            c.select_font_face(g.ftitle, 0, 1); c.set_font_size(80); e = c.text_extents(teks[:2]); c.move_to(-e[2] / 2 - e[0], 30); c.set_source_rgb(*g.on_acc); c.show_text(teks[:2])
    c.restore()


IKON = ["jam", "kalender", "uang", "koin", "dompet", "hati", "bintang", "centang", "silang", "hp", "rumah", "lampu", "api", "bumi", "buku", "naik", "turun",
        "cangkir", "makanan", "mobil", "pesawat", "otak", "peringatan", "hadiah", "keranjang", "gembok", "jam_pasir", "tetes", "daun", "matahari", "bulan",
        "orang", "target", "kunci", "tanya"]
