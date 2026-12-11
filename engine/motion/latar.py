"""Backgrounds. Static layer is drawn once; a cheap animated layer runs per frame."""
import math, random
import cairocffi as cairo
from .kanvas import W, H, mix, rrect


def _grain(c, r, n, a, dark):
    col = (1, 1, 1) if dark else (0, 0, 0)
    for _ in range(n):
        c.set_source_rgba(*col, r.random() * a); c.rectangle(r.random() * W, r.random() * H, 2, 2); c.fill()


def statis(g, kind):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
    r = random.Random(g.seed)
    c.set_source_rgb(*g.bg); c.paint()
    if kind == "glow":
        gr = cairo.RadialGradient(W / 2, H * 0.4, 60, W / 2, H * 0.4, 1000)
        gr.add_color_stop_rgba(0, *g.acc, 0.13); gr.add_color_stop_rgba(1, 0, 0, 0, 0); c.set_source(gr); c.paint()
        _grain(c, r, 2600, 0.07, g.dark)
    elif kind == "grid":
        col = mix(g.bg, g.ink, 0.12); c.set_source_rgb(*col)
        for i in range(0, W, 45):
            c.set_line_width(3 if i % 225 == 0 else 1); c.move_to(i + .5, 0); c.line_to(i + .5, H); c.stroke()
        for j in range(0, H, 45):
            c.set_line_width(3 if j % 225 == 0 else 1); c.move_to(0, j + .5); c.line_to(W, j + .5); c.stroke()
    elif kind == "kertas":
        _grain(c, r, 9000, 0.05, False)
        c.set_source_rgba(*mix(g.bg, (0.4, 0.3, 0.2), 0.3), 0.08)
        for _ in range(140):
            x, y = r.random() * W, r.random() * H; c.move_to(x, y); c.rel_line_to(r.uniform(-80, 80), r.uniform(-8, 8)); c.set_line_width(1.2); c.stroke()
        gr = cairo.RadialGradient(W / 2, H / 2, 300, W / 2, H / 2, 1200); gr.add_color_stop_rgba(0, 0, 0, 0, 0); gr.add_color_stop_rgba(1, 0.3, 0.2, 0.1, 0.25)
        c.set_source(gr); c.paint()
    elif kind == "kapur":
        _grain(c, r, 12000, 0.06, True)
        for _ in range(9):  # smudges
            x, y, rad = r.random() * W, r.random() * H, r.uniform(120, 320)
            gr = cairo.RadialGradient(x, y, 0, x, y, rad); gr.add_color_stop_rgba(0, 1, 1, 1, 0.05); gr.add_color_stop_rgba(1, 1, 1, 1, 0)
            c.set_source(gr); c.paint()
        c.set_source_rgb(*mix(g.bg, (0.35, 0.22, 0.1), 0.7)); c.rectangle(0, 0, W, 26); c.fill(); c.rectangle(0, H - 26, W, 26); c.fill()
    elif kind == "gradasi":
        gr = cairo.LinearGradient(0, 0, 0, H)
        gr.add_color_stop_rgb(0, *mix(g.bg, g.acc2, 0.25)); gr.add_color_stop_rgb(0.55, *g.bg); gr.add_color_stop_rgb(1, *mix(g.bg, g.acc, 0.3))
        c.set_source(gr); c.paint(); _grain(c, r, 2000, 0.05, g.dark)
    elif kind == "bintang":
        gr = cairo.LinearGradient(0, 0, 0, H); gr.add_color_stop_rgb(0, *mix(g.bg, (0, 0, 0), 0.3)); gr.add_color_stop_rgb(1, *mix(g.bg, g.acc2, 0.15))
        c.set_source(gr); c.paint()
    elif kind == "titik":
        col = mix(g.bg, g.ink, 0.08); c.set_source_rgb(*col)
        for j in range(0, H + 40, 40):
            for i in range(0, W + 40, 40):
                c.arc(i + (20 if (j // 40) % 2 else 0), j, 4, 0, 2 * math.pi); c.fill()
    elif kind == "diagonal":
        c.set_source_rgba(*g.ink, 0.06); c.set_line_width(18)
        for i in range(-H, W + H, 90):
            c.move_to(i, 0); c.line_to(i + H * 0.6, H); c.stroke()
    elif kind == "koran":
        _grain(c, r, 6000, 0.04, g.dark)
        c.set_source_rgba(*g.ink, 0.07)
        for j in range(240, H, 26):
            for col0 in (60, 560):
                if r.random() < 0.9: c.rectangle(col0, j, r.uniform(300, 460), 9); c.fill()
        c.set_source_rgba(*g.ink, 0.5); c.set_line_width(5); c.move_to(50, 200); c.line_to(W - 50, 200); c.stroke()
        c.set_line_width(2); c.move_to(50, 212); c.line_to(W - 50, 212); c.stroke()
    elif kind == "lantai":
        c.set_source_rgb(*mix(g.bg, g.acc, 0.35)); c.rectangle(0, H * 0.66, W, H * 0.34); c.fill()
        c.set_source_rgb(*mix(g.bg, g.ink, 0.35)); c.rectangle(0, H * 0.66, W, 8); c.fill()
    elif kind == "sorot":
        c.set_source_rgb(*mix(g.bg, (0, 0, 0), 0.4)); c.paint()
        gr = cairo.RadialGradient(W / 2, H * 0.42, 40, W / 2, H * 0.42, 700); gr.add_color_stop_rgba(0, *mix(g.bg, (1, 1, 1), 0.15), 1)
        gr.add_color_stop_rgba(1, 0, 0, 0, 0); c.set_source(gr); c.paint(); _grain(c, r, 2500, 0.06, True)
    elif kind == "blob":
        pass  # drawn animated
    return s


def animasi(c, g, kind, t):
    """per-frame layer (cheap)."""
    if kind == "bintang":
        r = random.Random(g.seed)
        for i in range(160):
            x, y = r.random() * W, r.random() * H * 0.9; ph = r.random() * 6.28; sz = r.uniform(1.5, 4)
            a = 0.35 + 0.45 * (0.5 + 0.5 * math.sin(t * r.uniform(1, 3) + ph))
            c.set_source_rgba(*g.ink, a); c.arc(x, y, sz, 0, 2 * math.pi); c.fill()
    elif kind == "blob":
        r = random.Random(g.seed)
        for i in range(5):
            x0, y0 = r.random() * W, r.random() * H; rad = r.uniform(180, 340)
            x = x0 + 60 * math.sin(t * 0.3 + i); y = y0 + 50 * math.cos(t * 0.25 + i * 2)
            col = [g.acc, g.acc2, g.panel][i % 3]
            gr = cairo.RadialGradient(x, y, 0, x, y, rad); gr.add_color_stop_rgba(0, *col, 0.22); gr.add_color_stop_rgba(1, *col, 0)
            c.set_source(gr); c.paint()
    elif kind == "glow":
        a = 0.04 + 0.03 * math.sin(t * 0.8)
        gr = cairo.RadialGradient(W / 2, H * 0.4, 50, W / 2, H * 0.4, 700); gr.add_color_stop_rgba(0, *g.acc, a); gr.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(gr); c.paint()
