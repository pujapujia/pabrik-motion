"""Peta asli dari data Natural Earth (domain publik), proyeksi Mercator, digambar dengan cairo."""
import json, math, os
import cairocffi as cairo
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEO = os.path.join(ROOT, "data", "aset", "peta", "ne_50m.geojson")
_geo = None


def _fitur():
    global _geo
    if _geo is None:
        if not os.path.exists(GEO): raise RuntimeError("Data peta belum ada (tekan 🔄 Update di bot).")
        _geo = json.load(open(GEO))["features"]
    return _geo


def my(lat): return math.log(math.tan(math.pi / 4 + math.radians(max(-80, min(80, lat))) / 2))


def gambar(tempat, keluar, W=3000):
    lons = [t["lon"] for t in tempat]; lats = [t["lat"] for t in tempat]
    lo0, lo1, la0, la1 = min(lons), max(lons), min(lats), max(lats)
    span = max(lo1 - lo0, (la1 - la0) * 1.6, 14)
    cx, cy = (lo0 + lo1) / 2, (la0 + la1) / 2
    LON0, LON1 = cx - span * 0.75, cx + span * 0.75
    lat_span = span * 0.62
    LAT0, LAT1 = max(-78, cy - lat_span), min(80, cy + lat_span)
    H = int(W * (my(LAT1) - my(LAT0)) / math.radians(LON1 - LON0)); H = max(900, min(H, 2600))
    def xy(lon, lat): return ((lon - LON0) / (LON1 - LON0) * W, (my(LAT1) - my(lat)) / (my(LAT1) - my(LAT0)) * H)
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
    g = cairo.RadialGradient(W * 0.55, H * 0.5, 100, W * 0.55, H * 0.5, W * 0.8)
    g.add_color_stop_rgb(0, 0.07, 0.17, 0.27); g.add_color_stop_rgb(1, 0.025, 0.06, 0.11)
    c.set_source(g); c.paint()
    c.set_source_rgba(0.6, 0.8, 1, 0.07); c.set_line_width(2)
    step = 5 if span < 40 else 10
    for lon in range(int(LON0 // step * step), int(LON1) + 1, step):
        x, _ = xy(lon, 0); c.move_to(x, 0); c.line_to(x, H); c.stroke()
    for lat in range(int(LAT0 // step * step), int(LAT1) + 1, step):
        _, y = xy(0, lat); c.move_to(0, y); c.line_to(W, y); c.stroke()
    for f in _fitur():
        geom = f["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for poly in polys:
            for ring in poly:
                for i, (lo, la) in enumerate(ring):
                    x, y = xy(lo, la); (c.move_to if i == 0 else c.line_to)(x, y)
                c.close_path()
    c.set_source_rgba(0.55, 0.85, 1, 0.18); c.set_line_width(14); c.stroke_preserve()
    c.set_source_rgb(0.80, 0.74, 0.60); c.fill_preserve()
    c.set_source_rgb(0.42, 0.36, 0.27); c.set_line_width(2.2); c.stroke()
    s.write_to_png(keluar)
    titik = [{"x": round(xy(t["lon"], t["lat"])[0], 1), "y": round(xy(t["lon"], t["lat"])[1], 1), "nama": t.get("nama", ""), "utama": bool(t.get("utama"))} for t in tempat]
    return {"w": W, "h": H, "titik": titik}


def rute(titik, n=24):
    """garis rute melengkung halus antar titik berurutan (koordinat piksel)."""
    out = []
    for a, b in zip(titik, titik[1:]):
        dx, dy = b["x"] - a["x"], b["y"] - a["y"]; L = math.hypot(dx, dy)
        for k in range(n + 1):
            u = k / n; bend = math.sin(math.pi * u) * L * 0.08
            out.append([round(a["x"] + dx * u + (-dy / (L or 1)) * bend, 1), round(a["y"] + dy * u + (dx / (L or 1)) * bend, 1)])
    return out
