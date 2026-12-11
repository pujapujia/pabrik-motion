"""Real map element (Natural Earth country shapes, Mercator). Animated: zoom from a wide view into the focus, highlighted countries
fill in, labels pop, pins drop, routes draw. Everything else in the frame stays the video's own style."""
import math
import numpy as np
import cairocffi as cairo
from engine import aset as A
from .kanvas import mix, rrect, clamp, ease, ease_io, prog_masuk, teks, font, lebar, hexrgb

WILAYAH = {  # lon1, lat1, lon2, lat2
    "dunia": (-170, -58, 190, 78), "asia_tenggara": (92, -12, 142, 24), "indonesia": (94, -11.5, 142, 7), "asia": (25, -12, 150, 62),
    "eropa": (-25, 34, 45, 71), "afrika": (-20, -36, 55, 38), "timur_tengah": (25, 12, 63, 42), "amerika_utara": (-170, 7, -50, 75),
    "amerika_selatan": (-85, -56, -32, 13), "oseania": (110, -48, 180, -5), "asia_timur": (95, 18, 147, 54), "asia_selatan": (60, 5, 98, 37),
    "kutub_utara": (-180, 60, 180, 84), "pasifik": (120, -50, 290, 60),
}


def _merc(lat): return math.degrees(math.log(math.tan(math.radians(45 + max(-84, min(84, lat)) / 2))))


def _bbox_el(el):
    """target view in (lon, merc-lat) from fokus countries / region / explicit bbox"""
    if el.get("bbox"):
        x1, y1, x2, y2 = el["bbox"]; return (x1, _merc(y1), x2, _merc(y2))
    w = str(el.get("wilayah") or "").lower().replace(" ", "_")
    if w in WILAYAH and not el.get("fokus"):
        x1, y1, x2, y2 = WILAYAH[w]; return (x1, _merc(y1), x2, _merc(y2))
    bs = []
    for q in el.get("fokus") or []:
        n = A.cari_negara(q)
        if n: bs.append(n["utama"])
    for p in el.get("pin") or []:
        bs.append((p["lon"], _merc(p["lat"]), p["lon"], _merc(p["lat"])))
    if not bs:
        x1, y1, x2, y2 = WILAYAH["dunia"]; return (x1, _merc(y1), x2, _merc(y2))
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def _fit(b, w, h, pad=0.22):
    """expand bbox to the box aspect with padding"""
    x1, y1, x2, y2 = b; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    bw, bh = max(x2 - x1, 2.0) * (1 + pad * 2), max(y2 - y1, 2.0) * (1 + pad * 2)
    if bw / bh > w / h: bh = bw * h / w
    else: bw = bh * w / h
    return (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2)


def _lerp_box(a, b, p):
    # interpolate in log-size so the zoom feels even
    ca = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2); cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    sa, sb = a[2] - a[0], b[2] - b[0]; s = math.exp(math.log(sa) + (math.log(sb) - math.log(sa)) * p)
    c = (ca[0] + (cb[0] - ca[0]) * p, ca[1] + (cb[1] - ca[1]) * p); asp = (a[3] - a[1]) / (a[2] - a[0])
    return (c[0] - s / 2, c[1] - s * asp / 2, c[0] + s / 2, c[1] + s * asp / 2)


def _warna(g, nama):
    return {"aksen": g.acc, "aksen2": g.acc2, "merah": (0.9, 0.3, 0.25), "hijau": (0.3, 0.72, 0.42), "biru": (0.25, 0.55, 0.9),
            "kuning": (0.98, 0.8, 0.25)}.get(nama or "aksen", hexrgb(nama) if str(nama).startswith("#") else g.acc)


def gambar(c, g, el, t, box):
    cx, cy, w, h = box
    p0 = prog_masuk(g, t, el["t0"])
    if p0 <= 0: return
    u = t - el["t0"]
    target = _fit(_bbox_el(el), w, h)
    zoom = el.get("zoom_dari", "dunia" if el.get("fokus") or el.get("wilayah") not in (None, "dunia") else None)
    if zoom:
        start = _fit(_bbox_el({"wilayah": zoom} if isinstance(zoom, str) else {"bbox": zoom}), w, h)
        view = _lerp_box(start, target, ease_io(clamp((u - 0.15) / 1.3)))
    else:
        view = target
    skala = "50m" if (view[2] - view[0]) < 70 else "110m"
    x1, y1, x2, y2 = view; sx = w / (x2 - x1); sy = h / (y2 - y1)
    X = lambda lon: cx - w / 2 + (lon - x1) * sx
    Y = lambda my: cy + h / 2 - (my - y1) * sy
    laut = mix(g.bg, (0.16, 0.42, 0.72), 0.55) if not g.dark else mix(g.bg, (0.12, 0.3, 0.55), 0.6)
    darat = mix(g.bg, (0.93, 0.9, 0.82), 0.8) if g.dark else mix(g.bg, (0.98, 0.96, 0.9), 0.6)
    garis = mix(darat, (0, 0, 0), 0.35)
    sorot = {}
    for s in el.get("sorot") or [{"negara": q} for q in el.get("fokus") or []]:
        n = A.cari_negara(s.get("negara") if isinstance(s, dict) else s, skala)
        if n: sorot[id(n)] = (n, _warna(g, s.get("warna") if isinstance(s, dict) else None))
    a = min(1.0, p0 * 2.5); hl = ease(clamp((u - (1.3 if zoom else 0.2)) / 0.5))
    c.save()
    rrect(c, cx - w / 2, cy - h / 2, w, h, 34); c.clip()
    c.set_source_rgba(*laut, a); c.paint()
    for n in A.peta(skala):
        b = n["bbox"]
        if b[2] < x1 or b[0] > x2 or b[3] < y1 or b[1] > y2: continue
        hit = sorot.get(id(n))
        for poly in n["poly"]:
            if poly[:, 0].max() < x1 or poly[:, 0].min() > x2: continue
            px = cx - w / 2 + (poly[:, 0] - x1) * sx; py = cy + h / 2 - (poly[:, 1] - y1) * sy
            c.new_path(); c.move_to(px[0], py[0])
            for i in range(1, len(px)): c.line_to(px[i], py[i])
            c.close_path()
            col = mix(darat, hit[1], hl) if hit else darat
            c.set_source_rgba(*col, a); c.fill_preserve()
            c.set_source_rgba(*garis, 0.7 * a); c.set_line_width(1.6 if skala == "110m" else 1.2); c.stroke()
    # routes
    for r in el.get("rute") or []:
        titik = r.get("titik", []) if isinstance(r, dict) else r
        pts = [(X(q[1]), Y(_merc(q[0]))) for q in titik if isinstance(q, (list, tuple)) and len(q) == 2]
        if len(pts) < 2: continue
        pr = ease_io(clamp((u - (1.6 if zoom else 0.3)) / 1.6)); seg = pr * (len(pts) - 1)
        c.new_path(); c.move_to(*pts[0])
        for i in range(1, len(pts)):
            if i <= seg: c.line_to(*pts[i])
            else:
                f = seg - (i - 1)
                if f > 0: c.line_to(pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f)
                break
        c.set_dash([18, 12]); c.set_source_rgba(*g.acc2, a); c.set_line_width(7); c.set_line_cap(1); c.stroke(); c.set_dash([])
    c.restore()
    # border of the map card
    rrect(c, cx - w / 2, cy - h / 2, w, h, 34); c.set_source_rgba(*mix(g.bg, g.ink, 0.5), 0.6 * a); c.set_line_width(4); c.stroke()
    # labels + pins (outside the clip so they are never cut)
    tl = 1.5 if zoom else 0.35
    for i, lb in enumerate(el.get("label") or []):
        q = prog_masuk(g, t, el["t0"] + tl + 0.25 * i)
        if q <= 0: continue
        if lb.get("negara"):
            n = A.cari_negara(lb["negara"], skala)
            if not n: continue
            lx, ly = X(n["tengah"][0]), Y(n["tengah"][1])
        else:
            lx, ly = X(lb.get("lon", 0)), Y(_merc(lb.get("lat", 0)))
        _plakat(c, g, lb.get("teks") or (A.cari_negara(lb.get("negara", ""), skala) or {}).get("label", ""), lx, ly, q, box)
    for i, pin in enumerate(el.get("pin") or []):
        q = prog_masuk(g, t, el["t0"] + tl + 0.2 + 0.3 * i)
        if q <= 0: continue
        px, py = X(pin["lon"]), Y(_merc(pin["lat"])); drop = (1 - ease(q)) * 60
        c.save(); c.translate(px, py - drop)
        c.new_path(); c.move_to(0, 0); c.curve_to(-26, -34, -26, -62, 0, -62); c.curve_to(26, -62, 26, -34, 0, 0)
        c.set_source_rgb(*_warna(g, pin.get("warna", "merah"))); c.fill_preserve(); c.set_source_rgb(0.1, 0.1, 0.1); c.set_line_width(3); c.stroke()
        c.new_path(); c.arc(0, -44, 9, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill(); c.restore()
        if pin.get("teks"): _plakat(c, g, pin["teks"], px, py - 100, q, box)


def _plakat(c, g, s, x, y, q, box):
    if not s: return
    cx, cy, w, h = box
    size = 46; font(c, g.fbody, size); tw = lebar(c, s)
    x = min(max(x, cx - w / 2 + tw / 2 + 30), cx + w / 2 - tw / 2 - 30); y = min(max(y, cy - h / 2 + 60), cy + h / 2 - 30)
    k = 0.6 + 0.4 * g.masuk(q)
    c.save(); c.translate(x, y); c.scale(k, k)
    rrect(c, -tw / 2 - 18, -size * 0.95, tw + 36, size * 1.35, 16); c.set_source_rgba(0.08, 0.08, 0.1, 0.85); c.fill()
    teks(c, g, s, 0, 0, size, (1, 1, 1), fam=g.fbody)
    c.restore()
