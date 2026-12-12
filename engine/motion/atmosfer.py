"""Cinematic backgrounds ("sinema" look): lit gradient + light pool behind the subject + vignette + grain, with a scene flavour per
palette (deep sea light shafts, night stars, studio spotlight, forest bokeh, sunset sun, bright sky clouds). The static layer is built
once with numpy/OpenCV at half size; the per-frame layer is a few dozen drifting particles."""
import math, random
import numpy as np
import cv2
import cairocffi as cairo
from .kanvas import W, H, mix, hexrgb

HW, HH = W // 2, H // 2


def _rgb(c): return np.array(c, np.float32)


def _radial(cx, cy, rx, ry):
    yy, xx = np.mgrid[0:HH, 0:HW].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    return np.clip(1 - d, 0, 1) ** 2


def _blend(img, col, mask, a=1.0):
    m = (mask * a)[..., None]
    return img * (1 - m) + _rgb(col)[None, None, :] * m


def statis(g):
    jenis = getattr(g, "atmos", "studio"); r = random.Random(g.seed)
    top = mix(g.bg, g.bg2, 0.9); bot = mix(g.bg, (0, 0, 0), 0.25)
    t = np.linspace(0, 1, HH, dtype=np.float32)[:, None, None]
    img = _rgb(top)[None, None, :] * (1 - t) + _rgb(bot)[None, None, :] * t
    img = np.repeat(img, HW, axis=1)
    pool = mix(g.bg2, (1, 1, 1), 0.18)
    img = _blend(img, pool, _radial(HW * 0.5, HH * 0.43, HW * 0.75, HH * 0.36), 0.55)       # light pool behind the subject
    if jenis == "laut":
        sh = np.zeros((HH, HW), np.float32)
        for i in range(7):   # light shafts from the surface
            x0 = r.uniform(-0.1, 1.1) * HW; wdt = r.uniform(18, 60); ang = r.uniform(-0.35, 0.15)
            pts = np.array([[x0 - wdt, 0], [x0 + wdt, 0], [x0 + wdt * 3 + ang * HH, HH * 0.85], [x0 - wdt * 3 + ang * HH, HH * 0.85]], np.int32)
            cv2.fillConvexPoly(sh, pts, r.uniform(0.25, 0.6))
        sh = cv2.GaussianBlur(sh, (0, 0), 18) * np.linspace(1, 0, HH, dtype=np.float32)[:, None]
        img = _blend(img, mix(g.bg2, (1, 1, 1), 0.5), sh, 0.45)
    elif jenis == "malam":
        neb = np.zeros((HH, HW), np.float32)
        for i in range(5): cv2.circle(neb, (r.randint(0, HW), r.randint(0, HH // 2)), r.randint(80, 200), r.uniform(0.3, 0.7), -1)
        img = _blend(img, g.acc2, cv2.GaussianBlur(neb, (0, 0), 60), 0.25)
    elif jenis == "studio":
        cone = np.zeros((HH, HW), np.float32)
        cv2.fillConvexPoly(cone, np.array([[HW * 0.42, 0], [HW * 0.58, 0], [HW * 0.85, HH * 0.66], [HW * 0.15, HH * 0.66]], np.int32), 0.6)
        img = _blend(img, mix(g.bg2, (1, 1, 1), 0.35), cv2.GaussianBlur(cone, (0, 0), 30), 0.35)
        floor = _radial(HW * 0.5, HH * 0.64, HW * 0.48, HH * 0.07)
        img = _blend(img, mix(g.bg2, (1, 1, 1), 0.3), floor, 0.5)
    elif jenis == "hutan":
        bok = np.zeros((HH, HW, 3), np.float32)
        for i in range(26):
            col = _rgb(r.choice([g.acc, g.acc2, mix(g.acc2, (1, 1, 1), 0.4)]))
            cv2.circle(bok, (r.randint(0, HW), r.randint(0, HH)), r.randint(8, 34), tuple(float(x) for x in col * r.uniform(0.25, 0.6)), -1)
        img = img + cv2.GaussianBlur(bok, (0, 0), 6)
    elif jenis == "senja":
        img = _blend(img, mix(g.acc, (1, 0.95, 0.8), 0.5), _radial(HW * 0.5, HH * 0.2, HW * 0.55, HH * 0.22), 0.7)
        img = _blend(img, mix(g.acc2, g.bg, 0.3), _radial(HW * 0.5, HH * 0.55, HW * 1.2, HH * 0.18), 0.35)
    elif jenis == "langit":
        cl = np.zeros((HH, HW), np.float32)
        for i in range(9):
            cx, cy = r.randint(-40, HW + 40), r.randint(20, int(HH * 0.75))
            for j in range(4): cv2.ellipse(cl, (cx + r.randint(-60, 60), cy + r.randint(-14, 14)), (r.randint(40, 90), r.randint(18, 34)), 0, 0, 360, 1.0, -1)
        img = _blend(img, (1, 1, 1), cv2.GaussianBlur(cl, (0, 0), 10), 0.5)
    vig = _radial(HW * 0.5, HH * 0.45, HW * 1.05, HH * 0.78)
    img = img * (0.45 + 0.55 * np.clip(vig * 1.6, 0, 1))[..., None]
    img = img + np.random.default_rng(g.seed).normal(0, 0.012, (HH, HW, 1)).astype(np.float32)   # grain against banding
    img = np.clip(img * 255, 0, 255).astype(np.uint8)
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    a = np.ndarray((H, W, 4), np.uint8, s.get_data()); a[..., 0] = img[..., 2]; a[..., 1] = img[..., 1]; a[..., 2] = img[..., 0]; a[..., 3] = 255
    s.mark_dirty()
    return s


def animasi(c, g, t):
    jenis = getattr(g, "atmos", "studio"); r = random.Random(g.seed + 7)
    n = {"laut": 46, "malam": 70, "studio": 30, "hutan": 26, "senja": 30, "langit": 14}.get(jenis, 30)
    for i in range(n):
        x0, y0 = r.random() * W, r.random() * H; sp = r.uniform(8, 30); sz = r.uniform(2, 7); ph = r.random() * 6.28
        if jenis == "malam":
            a = 0.25 + 0.5 * (0.5 + 0.5 * math.sin(t * r.uniform(1, 3) + ph)); x, y = x0, y0 * 0.8; sz *= 0.6; col = (1, 1, 1)
        elif jenis == "hutan":   # fireflies
            x = x0 + 30 * math.sin(t * 0.6 + ph); y = y0 + 24 * math.cos(t * 0.5 + ph * 2); a = 0.3 + 0.6 * (0.5 + 0.5 * math.sin(t * 2 + ph)); col = g.acc; sz *= 1.4
        else:                    # dust / marine snow drifting
            y = (y0 - t * sp * (1 if jenis != "laut" else -0.6)) % H; x = x0 + 14 * math.sin(t * 0.4 + ph); a = 0.18 + 0.25 * r.random()
            col = mix(g.bg2, (1, 1, 1), 0.7)
        gr = cairo.RadialGradient(x, y, 0, x, y, sz * 2.5)
        gr.add_color_stop_rgba(0, *col, a); gr.add_color_stop_rgba(1, *col, 0)
        c.set_source(gr); c.arc(x, y, sz * 2.5, 0, 2 * math.pi); c.fill()
