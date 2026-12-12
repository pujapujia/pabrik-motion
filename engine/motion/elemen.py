"""Scene elements. Each draw function: fn(c, g, el, t, box) where box = (cx, cy, w, h) and el['t0'] = entrance time.
Element types (what Claude may use) are listed in JENIS; anything unknown is skipped safely."""
import zlib, json
import math, os, random, re, sys
import cairocffi as cairo
from .kanvas import (W, H, teks, masuk_teks, prog_masuk, isi, garis, mix, rrect, clamp, ease, ease_io, wrap, font, lebar, fit_size)
from .tokoh import tokoh as draw_tokoh, ayam as draw_ayam, POSES, MOODS, PROPS
from .ikon import ikon as draw_ikon, IKON

ATAS = {"judul", "sorot", "harga"}          # go to the title zone
OVERLAY = {"stempel"}


def _scale_in(g, t, t0):
    p = prog_masuk(g, t, t0)
    return 0.0 if p <= 0 else (0.5 + 0.5 * g.masuk(p)), min(1.0, p * 2.5)


def judul(c, g, el, t, box):
    cx, y, w, _ = box
    s = g.T(el.get("text", ""))
    anchor = el.get("_anchor", "c"); rot = el.get("_rot", 0.0)
    size = {"besar": 150, "sedang": 104, "kecil": 64}.get(el.get("ukuran", "besar"), 120)
    col = {"aksen": g.acc, "redup": g.dim}.get(el.get("warna"), g.ink)
    gaya = g.k.get("judul", "polos")
    lines, size = wrap(c, g.ftitle, s, size, w - (60 if gaya in ("kotak", "stiker") else 0), max_lines=2)
    p = prog_masuk(g, t, el["t0"])
    if p <= 0 or getattr(g, "_skip_teks", False): return len(lines) * size * (1.14 if gaya == "kotak" else 1.04) + (30 if gaya in ("stiker", "garis") else 0)
    lh = size * (1.14 if gaya in ("kotak",) else 1.04)
    font(c, g.ftitle, size); ws = [lebar(c, ln) for ln in lines]
    c.save(); c.translate(cx, y); c.rotate(rot)
    if gaya == "stiker":
        mw = max(ws) + 70; x0 = -mw / 2 if anchor == "c" else -30
        k = g.masuk(p); c.save(); c.translate(x0 + mw / 2, (len(lines) - 1) * lh / 2 - size * 0.35); c.rotate(-0.035); c.scale(k, k)
        rrect(c, -mw / 2 + 8, -len(lines) * lh / 2 - 22 + 10, mw, len(lines) * lh + 44, 26); c.set_source_rgba(0, 0, 0, 0.25); c.fill()
        rrect(c, -mw / 2, -len(lines) * lh / 2 - 22, mw, len(lines) * lh + 44, 26); c.set_source_rgb(*mix(g.ink, (1, 1, 1), 0.9) if not g.dark else (0.98, 0.97, 0.94)); c.fill()
        c.restore(); col = (0.08, 0.08, 0.1) if col == g.ink else col
    for i, ln in enumerate(lines):
        yy = i * lh; ti = el["t0"] + i * 0.08
        if gaya == "kotak":
            q = g.masuk(prog_masuk(g, t, ti)); bwid = (ws[i] + 44) * q
            bx = -ws[i] / 2 - 22 if anchor == "c" else -22
            rrect(c, bx, yy - size * 0.86, bwid, size * 1.06, 10); c.set_source_rgb(*g.acc); c.fill()
            masuk_teks(c, g, ln, 0, yy, size, g.on_acc, t, ti + 0.06, anchor=anchor)
        elif gaya == "dua_warna" and i == 0 and " " in ln:
            first, rest = ln.split(" ", 1); font(c, g.ftitle, size); fw = lebar(c, first + " ")
            x0 = -ws[i] / 2 if anchor == "c" else 0
            masuk_teks(c, g, first, x0, yy, size, g.acc, t, ti, anchor="l")
            masuk_teks(c, g, rest, x0 + fw, yy, size, col, t, ti + 0.1, anchor="l")
        elif gaya == "bayang":
            masuk_teks(c, g, ln, 9, yy + 10, size, g.acc2, t, ti, anchor=anchor)
            masuk_teks(c, g, ln, 0, yy, size, col, t, ti, anchor=anchor)
        else:
            masuk_teks(c, g, ln, 0, yy, size, col, t, ti, anchor=anchor)
    if gaya == "garis":
        q = ease(prog_masuk(g, t, el["t0"] + 0.25)); lw = ws[-1] * q; ly = (len(lines) - 1) * lh + size * 0.2
        x0 = -ws[-1] / 2 if anchor == "c" else 0
        c.new_path(); c.move_to(x0, ly)
        for k in range(1, 21): c.line_to(x0 + lw * k / 20, ly + 5 * math.sin(k * 1.3))
        c.set_source_rgba(*g.acc, 0.9); c.set_line_width(max(10, size * 0.12)); c.set_line_cap(1); c.stroke()
    c.restore()
    return len(lines) * lh + (30 if gaya in ("stiker", "garis") else 0)


def sorot(c, g, el, t, box):
    cx, y, w, _ = box
    p = prog_masuk(g, t, el["t0"])
    s = g.T(el.get("text", "")); size = 74
    if p <= 0 or getattr(g, "_skip_teks", False): return fit_size(c, g.ftitle, s, size, w - 80) * 1.6
    size = fit_size(c, g.ftitle, s, size, w - 80)
    font(c, g.ftitle, size); tw = lebar(c, s)
    sc = 0.4 + 0.6 * g.masuk(p); rot = el.get("miring", -0.03)
    bg = g.acc2 if el.get("warna") == "aksen2" else g.acc
    fg = (0.07, 0.07, 0.08) if sum(bg) > 1.6 else (1, 1, 1)
    if getattr(g, "sinema", False):   # clean white label like a news/explainer pill
        rot = 0.0; fg = mix(bg, (0, 0, 0), 0.55); bg = (0.97, 0.97, 0.96)
    c.save(); c.translate(cx, y + size * 0.6); c.rotate(rot); c.scale(sc, sc)
    rrect(c, -tw / 2 - 30, -size * 0.95, tw + 60, size * 1.4, 18); isi(c, g, bg)
    c.move_to(-tw / 2, size * 0.18); c.set_source_rgb(*fg); c.show_text(s); c.restore()
    return size * 1.6


def harga(c, g, el, t, box):
    cx, y, w, _ = box
    if t < el["t0"] or getattr(g, "_skip_teks", False): return 190
    if el.get("coret"):
        teks(c, g, el["coret"], cx, y + 50, 60, g.dim, fam=g.fbody)
        font(c, g.fbody, 60); lw = lebar(c, el["coret"])
        p = ease(prog_masuk(g, t, el["t0"] + 0.3)); c.set_source_rgb(*g.acc2); c.set_line_width(7)
        c.move_to(cx - lw / 2 - 10, y + 32); c.line_to(cx - lw / 2 - 10 + (lw + 20) * p, y + 32); c.stroke()
    masuk_teks(c, g, el.get("harga", ""), cx, y + 160, 130, g.acc, t, el["t0"] + 0.4)
    return 190


def angka(c, g, el, t, box):
    cx, cy, w, h = box
    s = el.get("text", ""); sub = el.get("sub", "")
    size = fit_size(c, g.ftitle, s, 420, w * 0.95)
    masuk_teks(c, g, s, cx, cy + size * 0.3, size, g.acc, t, el["t0"], shadow=g.ilu == "bayangan")
    if sub: masuk_teks(c, g, g.T(sub), cx, cy + size * 0.3 + 120, 100, g.ink, t, el["t0"] + 0.25, maxw=w)


def hitung(c, g, el, t, box):
    cx, cy, w, h = box
    if t < el["t0"]: return
    a, b = float(el.get("dari", 0)), float(el.get("ke", 100)); dec = int(el.get("desimal", 0))
    p = ease_io((t - el["t0"]) / float(el.get("lama", 1.4)))
    v = a + (b - a) * p
    s = f"{v:,.{dec}f}".replace(",", "#").replace(".", ",").replace("#", ".")
    s = el.get("awalan", "") + s + el.get("akhiran", "")
    size = fit_size(c, g.ftitle, s, 220, w * 0.95)
    teks(c, g, s, cx, cy + size * 0.35, size, g.acc if p >= 1 else g.ink, scale=1.0 + (0.08 if 0.98 < p < 1 else 0))
    if el.get("sub"): masuk_teks(c, g, g.T(el["sub"]), cx, cy + size * 0.35 + 100, 70, g.dim, t, el["t0"], fam=g.fbody)


def tokoh(c, g, el, t, box):
    cx, cy, w, h = box
    cast = getattr(g, "cast", {}) or {}
    if el.get("pemeran") in cast:
        p = prog_masuk(g, t, el["t0"])
        if p <= 0: return
        pm = cast[el["pemeran"]]; s = min(h / 470.0, 1.25) * float(el.get("skala", 1.0))
        spk = g.pembicara(t) if hasattr(g, "pembicara") else None
        draw_ayam(c, g, cx, cy + h / 2 - 10, s, pose=el.get("pose", "idle"), t=t - el["t0"], mood=el.get("mood", "neutral"),
                  warna=pm.get("warna", "putih"), aksesori=pm.get("aksesori", ""), bicara=(spk == el["pemeran"]), prop=el.get("prop"),
                  alpha=min(1, p * 3), face=-1 if el.get("hadap") == "kiri" else 1, seed=zlib.crc32(el["pemeran"].encode()) % 97)
        return
    if getattr(g, "sinema", False):   # cinematic look: an expressive shaded emoji face / person instead of a drawn figure
        nm = POSE_EMOJI.get(el.get("pose")) or WAJAH.get(el.get("mood"), WAJAH["neutral"])
        return benda(c, g, dict(el, emoji=nm, items=None, label=el.get("pikiran")), t, box)
    var = g.k.get("tokoh", "hoodie")
    if var == "tanpa":  # no character in this style: show the prop/mood as an icon instead
        nm = {"phone": "hp", "book": "buku", "cup": "cangkir", "money": "uang", "coin": "koin", "jar": "koin", "calc": "target", "bag": "keranjang"}.get(el.get("prop"), "orang")
        return draw_ikon(c, g, nm, cx, cy, min(w, h) * 0.6, t=t)
    p = prog_masuk(g, t, el["t0"])
    if p <= 0: return
    s = min(h / 520.0, 1.35) * float(el.get("skala", 1.0))
    alpha = min(1, p * 3)
    draw_tokoh(c, g, var, cx, cy + h / 2 - 10, s, pose=el.get("pose", "idle"), t=t - el["t0"], mood=el.get("mood", "neutral"),
               prop=el.get("prop"), alpha=alpha, face=-1 if el.get("hadap") == "kiri" else 1, seed=g.seed)
    if el.get("pikiran"):  # thought bubble
        q = prog_masuk(g, t, el["t0"] + 0.3)
        if q > 0:
            bx, by = cx + 150 * s, cy - h / 2 + 30
            s2 = g.T(el["pikiran"]); font(c, g.fbody, 40); tw = min(lebar(c, s2), 360)
            c.save(); c.translate(bx, by); c.scale(g.masuk(q), g.masuk(q))
            rrect(c, -tw / 2 - 26, -44, tw + 52, 76, 38); isi(c, g, (0.98, 0.98, 0.97))
            c.new_path(); c.arc(-tw / 2, 50, 12, 0, 2 * math.pi); isi(c, g, (0.98, 0.98, 0.97))
            teks(c, g, s2, 0, 8, 40, (0.1, 0.1, 0.12), fam=g.fbody, maxw=360); c.restore()


def ikon(c, g, el, t, box):
    cx, cy, w, h = box
    if getattr(g, "sinema", False) and el.get("nama") in IKON_EMOJI and not el.get("teks"):
        return benda(c, g, dict(el, emoji=IKON_EMOJI[el["nama"]], items=None, skala=0.62), t, box)
    sc, a = _scale_in(g, t, el["t0"])
    if sc <= 0: return
    size = min(w, h) * 0.7 * sc
    draw_ikon(c, g, el.get("nama", "bintang"), cx, cy - (30 if el.get("label") else 0), size, t=t, teks=el.get("teks"))
    if el.get("label"): masuk_teks(c, g, g.T(el["label"]), cx, cy + size * 0.55 + 30, 56, g.ink, t, el["t0"] + 0.15, fam=g.fbody, maxw=w)


def _chart_fn(el):
    j = el.get("bentuk", "naik")
    if el.get("nilai"):
        vals = [float(v) for v in el["nilai"]]
        def f(x):
            i = x * (len(vals) - 1); a = int(i); b = min(a + 1, len(vals) - 1); r = i - a
            return vals[a] + (vals[b] - vals[a]) * r
        return f, min(vals + [0]), max(vals) * 1.08 or 1
    if j == "turun": return (lambda x: 0.99 ** (365 * x)), 0, 1.1
    if j == "kurva_majemuk": return (lambda x: 1.01 ** (365 * x) - 1), 0, 37.8
    if j == "datar_lalu_naik": return (lambda x: 0.02 * x if x < 0.7 else 0.014 + (x - 0.7) ** 2 * 11), 0, 1.0
    return (lambda x: 1.01 ** (365 * x)), 0, 38


def grafik(c, g, el, t, box):
    cx, cy, w, h = box
    x0, y0, x1, y1 = cx - w / 2 + 30, cy + h / 2 - 60, cx + w / 2 - 30, cy - h / 2 + (250 if el.get("tokoh_jalan") else 40)
    pa = ease(prog_masuk(g, t, el["t0"]))
    if pa <= 0: return
    c.set_source_rgba(*g.dim, pa); c.set_line_width(4)
    c.move_to(x0, y0 - (y0 - y1) * pa); c.line_to(x0, y0); c.line_to(x0 + (x1 - x0) * pa, y0); c.stroke()
    for s, xx, an in ((el.get("label_awal"), x0, "l"), (el.get("label_akhir"), x1, "r")):
        if s: teks(c, g, g.T(s), xx, y0 + 56, 40, g.dim, fam=g.fbody, anchor=an, alpha=pa)
    f, lo, hi = _chart_fn(el)
    dur = float(el.get("lama", 2.0))
    prog = ease_io((t - el["t0"] - 0.2) / dur)
    n = int(200 * prog)
    if n < 2: return
    col = g.acc if el.get("bentuk") != "turun" else g.ink
    c.new_path(); pt = None
    for i in range(n + 1):
        x = i / 200; px = x0 + (x1 - x0) * x; py = y0 - (y0 - y1) * (f(x) - lo) / (hi - lo)
        (c.move_to if i == 0 else c.line_to)(px, py); pt = (px, py)
    garis(c, g, col, 10)
    if prog < 1: c.new_path(); c.arc(*pt, 14, 0, 2 * math.pi); isi(c, g, g.acc2)
    if el.get("tokoh_jalan") and g.k.get("tokoh") != "tanpa":
        draw_tokoh(c, g, g.k["tokoh"], pt[0], pt[1] - 4, 0.5, pose="walk", t=t, mood="happy", seed=g.seed)


def batang(c, g, el, t, box):
    cx, cy, w, h = box
    items = el.get("items", [])[:5]
    if not items: return
    mx = max(float(i.get("nilai", 0)) for i in items) or 1
    n = len(items); bw = min(170, (w - 40) / n * 0.62); gap = (w - 40) / n
    base = cy + h / 2 - 90
    for i, it in enumerate(items):
        p = ease(prog_masuk(g, t, el["t0"] + i * 0.18) * 0.999 + 0.001) if t >= el["t0"] + i * 0.18 else 0
        if p <= 0: continue
        x = cx - w / 2 + 20 + gap * (i + 0.5); bh = (h - 220) * float(it.get("nilai", 0)) / mx * ease(clamp((t - el["t0"] - i * 0.18) / 0.8))
        col = g.acc if i == int(el.get("sorot", 0)) else mix(g.acc2, g.bg, 0.15)
        rrect(c, x - bw / 2, base - bh, bw, max(bh, 2), 12); isi(c, g, col)
        teks(c, g, g.T(str(it.get("label", ""))), x, base + 56, 40, g.ink, fam=g.fbody, maxw=gap - 10, alpha=p)
        lab = str(it.get("teks", it.get("nilai", "")))
        teks(c, g, lab, x, base - bh - 20, 50, g.ink, alpha=p, maxw=gap)


def daftar(c, g, el, t, box):
    cx, cy, w, h = box
    items = el.get("items", [])[:5]; n = len(items)
    if not n: return
    cues = el.get("t_items") or [el["t0"] + i * 0.6 for i in range(n)]
    row = min(170, h / n); y = cy - row * n / 2 + row / 2
    for i, it in enumerate(items):
        p = prog_masuk(g, t, cues[i])
        if p <= 0: continue
        yy = y + i * row; xoff = 60 * (1 - g.masuk(p))
        rrect(c, cx - w / 2 + 10 + xoff, yy - row * 0.42, w - 20, row * 0.84, 22); isi(c, g, g.panel, alpha=min(1, p * 2))
        c.new_path(); c.arc(cx - w / 2 + 75 + xoff, yy, 40, 0, 2 * math.pi); isi(c, g, g.acc)
        teks(c, g, str(el.get("mulai", 1) + i if not el.get("mundur") else n - i), cx - w / 2 + 75 + xoff, yy + 18, 50, g.on_acc)
        lines, sz = wrap(c, g.fbody, str(it), 52, w - 200, max_lines=2)
        for j, ln in enumerate(lines):
            teks(c, g, ln, cx - w / 2 + 140 + xoff, yy + 16 + (j - (len(lines) - 1) / 2) * sz * 1.05, sz, g.ink, fam=g.fbody, anchor="l", alpha=min(1, p * 2))


def versus(c, g, el, t, box):
    cx, cy, w, h = box
    for side, sx, key in ((-1, cx - w / 4, "kiri"), (1, cx + w / 4, "kanan")):
        d = el.get(key, {}); t0 = el["t0"] + (0 if side < 0 else 0.35)
        p = prog_masuk(g, t, t0)
        if p <= 0: continue
        rrect(c, sx - w / 4 + 12, cy - h / 2 + 20, w / 2 - 24, h - 40, 28); isi(c, g, g.panel if side < 0 else mix(g.panel, g.acc, 0.12), alpha=min(1, p * 2))
        if d.get("ikon"): draw_ikon(c, g, d["ikon"], sx, cy - 40, min(w / 2, h) * 0.42 * g.masuk(p), t=t)
        teks(c, g, g.T(d.get("judul", "")), sx, cy + h / 2 - 90, 64, g.acc if side > 0 else g.ink, maxw=w / 2 - 60, alpha=min(1, p * 2))
    pv = prog_masuk(g, t, el["t0"] + 0.2)
    if pv > 0:
        c.new_path(); c.arc(cx, cy, 58 * g.masuk(pv), 0, 2 * math.pi); isi(c, g, g.acc2)
        teks(c, g, "VS", cx, cy + 22, 60, (0.08, 0.08, 0.1), scale=g.masuk(pv))


def kutipan(c, g, el, t, box):
    cx, cy, w, h = box
    s = el.get("text", ""); p = prog_masuk(g, t, el["t0"])
    if p <= 0: return
    teks(c, g, "“", cx - w / 2 + 40, cy - h / 2 + 170, 260, g.acc, fam="DejaVu Serif", anchor="l", alpha=min(1, p * 2))
    lines, sz = wrap(c, g.ftitle, s, 92, w - 60, max_lines=6)
    tot = len(lines) * sz * 1.15; y = cy - tot / 2 + sz
    words_done = 0
    for i, ln in enumerate(lines):
        q = prog_masuk(g, t, el["t0"] + 0.25 * i)
        masuk_teks(c, g, ln, cx, y + i * sz * 1.15, sz, g.ink, t, el["t0"] + 0.25 * i)
    if el.get("oleh"): masuk_teks(c, g, "— " + el["oleh"], cx, y + len(lines) * sz * 1.15 + 40, 48, g.dim, t, el["t0"] + 0.3 * len(lines), fam=g.fbody)


_foto_cache = {}


def _foto_surface(path):
    if path in _foto_cache: return _foto_cache[path]
    s = None
    try:
        if path.lower().endswith(".png"):
            s = cairo.ImageSurface.create_from_png(path)
        else:
            from PIL import Image
            import io
            im = Image.open(path).convert("RGBA"); im.thumbnail((1400, 1400)); b = io.BytesIO(); im.save(b, "PNG"); b.seek(0)
            s = cairo.ImageSurface.create_from_png(b)
    except Exception as e:
        print("foto gagal", path, e)
    _foto_cache[path] = s; return s


def foto(c, g, el, t, box):
    cx, cy, w, h = box
    path = el.get("_path")
    s = _foto_surface(path) if path else None
    p = prog_masuk(g, t, el["t0"])
    if p <= 0 or s is None: return
    iw, ih = s.get_width(), s.get_height()
    k = min(w / iw, h / ih) * 0.92 * (0.8 + 0.2 * g.masuk(p))
    zoom = 1 + 0.06 * clamp((t - el["t0"]) / 6)  # slow ken burns
    pw, ph = iw * k, ih * k
    c.save(); c.translate(cx, cy); c.rotate(float(el.get("miring", 0.0)))
    if not el.get("_transparan"):
        rrect(c, -pw / 2 - 14, -ph / 2 - 14, pw + 28, ph + 28, 26); isi(c, g, (0.98, 0.98, 0.97))
        rrect(c, -pw / 2, -ph / 2, pw, ph, 16); c.clip()
    c.scale(k * zoom, k * zoom); c.set_source_surface(s, -iw / 2, -ih / 2); c.paint_with_alpha(min(1, p * 2.5)); c.restore()


def progres(c, g, el, t, box):
    cx, cy, w, h = box
    p = ease(prog_masuk(g, t, el["t0"]))
    if p <= 0: return
    v = clamp(float(el.get("nilai", 0.5))); bw = w - 80
    rrect(c, cx - bw / 2, cy - 36, bw, 72, 36); isi(c, g, mix(g.panel, g.ink, 0.18), alpha=p)
    fill = max(16, bw * v * ease_io((t - el["t0"]) / 1.2))
    rrect(c, cx - bw / 2 + 6, cy - 30, fill - 12 if fill > 20 else 8, 60, 30); isi(c, g, g.acc)
    if el.get("label"): teks(c, g, g.T(el["label"]), cx, cy + 120, 52, g.dim, fam=g.fbody, alpha=p, maxw=w)


def kerumunan(c, g, el, t, box):
    cx, cy, w, h = box
    n = int(el.get("n", 5)); stop_t = el.get("t_berhenti")
    var = g.k.get("tokoh", "hoodie")
    if var == "tanpa" or var.startswith("maskot"): var = "hoodie"
    cols = [g.acc2, mix(g.acc, g.ink, 0.5), g.acc, mix(g.acc2, g.bg, 0.4), mix(g.dim, g.acc2, 0.5)]
    for i in range(n):
        x = cx - w / 2 + w / n * (i + 0.5)
        hero = i == n // 2
        stopped = stop_t is not None and not hero and t > stop_t + i * 0.1
        p = prog_masuk(g, t, el["t0"] + i * 0.06)
        if p <= 0: continue
        draw_tokoh(c, g, var if hero else ("rambut_panjang" if i % 2 else var), x, cy + h / 2 - 20, min(0.62, w / n / 260),
                   pose="tired" if stopped else "walk", t=t + i * 0.3, mood="tired" if stopped else "happy",
                   alpha=(0.35 if stopped else 1.0) * min(1, p * 2), face=-1 if stopped else 1, top=g.acc if hero else cols[i % len(cols)], seed=g.seed + i)


def linimasa(c, g, el, t, box):
    cx, cy, w, h = box
    items = el.get("items", [])[:5]; n = len(items)
    if not n: return
    p = ease(prog_masuk(g, t, el["t0"]))
    x0, x1 = cx - w / 2 + 50, cx + w / 2 - 50
    c.move_to(x0, cy); c.line_to(x0 + (x1 - x0) * p, cy); garis(c, g, g.dim, 8)
    cues = el.get("t_items") or [el["t0"] + 0.3 + i * 0.5 for i in range(n)]
    for i, it in enumerate(items):
        q = prog_masuk(g, t, cues[i])
        if q <= 0: continue
        x = x0 + (x1 - x0) * (i / max(1, n - 1)); r = 26 * g.masuk(q)
        c.new_path(); c.arc(x, cy, r, 0, 2 * math.pi); isi(c, g, g.acc if i == n - 1 else g.acc2)
        up = i % 2 == 0
        lab = it if isinstance(it, str) else it.get("label", "")
        lines, sz = wrap(c, g.fbody, g.T(lab), 44, w / n + 40, max_lines=2)
        for j, ln in enumerate(lines):
            teks(c, g, ln, x, cy + (-70 - (len(lines) - 1 - j) * sz if up else 90 + j * sz), sz, g.ink, fam=g.fbody, alpha=min(1, q * 2), maxw=w / n + 60)


def stempel(c, g, el, t, box):
    cx, cy, w, h = box
    p = prog_masuk(g, t, el["t0"])
    if p <= 0: return
    s = g.T(el.get("text", "")); sc = 1.8 - 0.8 * ease(p)
    font(c, g.ftitle, 84); tw = lebar(c, s)
    c.save(); c.translate(cx + float(el.get("dx", 150)), cy + float(el.get("dy", -190))); c.rotate(-0.12); c.scale(sc, sc)
    rrect(c, -tw / 2 - 30, -84, tw + 60, 116, 14)
    c.set_source_rgba(*g.acc2, min(1, p * 2)); c.set_line_width(10); c.stroke()
    c.move_to(-tw / 2, 0); c.set_source_rgba(*g.acc2, min(1, p * 2)); c.show_text(s); c.restore()



# ---------------------------------------------------------------- topic drawing (SVG written by Claude for this exact sentence)
_svg_cache = {}
_SVG_BAD = re.compile(r"<script.*?</script>|<foreignObject.*?</foreignObject>|<(?:script|foreignObject|iframe|image)[^>]*/?>|\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", re.S | re.I)


def bersihkan_svg(svg):
    """drop scripts, external images/links and event handlers; returns '' if it is not an SVG"""
    svg = (svg or "").strip()
    if "<svg" not in svg or len(svg) > 120000: return ""
    svg = svg[svg.find("<svg"):svg.rfind("</svg>") + 6]
    svg = _SVG_BAD.sub("", svg)
    svg = re.sub(r'(?:xlink:)?href\s*=\s*"(?!#)[^"]*"', "", svg)
    if "xmlns=" not in svg[:300]: svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return svg


def _viewbox(svg):
    m = re.search(r'viewBox\s*=\s*"([\d.\-\s,]+)"', svg)
    if m:
        v = [float(x) for x in re.split(r"[\s,]+", m.group(1).strip()) if x]
        if len(v) == 4 and v[2] > 0 and v[3] > 0: return v[2], v[3]
    mw = re.search(r'<svg[^>]*\swidth\s*=\s*"([\d.]+)', svg); mh = re.search(r'<svg[^>]*\sheight\s*=\s*"([\d.]+)', svg)
    return (float(mw.group(1)), float(mh.group(1))) if mw and mh else (800.0, 800.0)


def svg_surface(svg, bw, bh):
    key = (zlib.crc32(svg.encode()), int(bw), int(bh))
    if key in _svg_cache: return _svg_cache[key]
    sfc = None
    try:
        import cairosvg, io
        clean = bersihkan_svg(svg)
        if clean:
            vw, vh = _viewbox(clean); k = min(bw / vw, bh / vh)
            png = cairosvg.svg2png(bytestring=clean.encode(), output_width=max(8, int(vw * k)), output_height=max(8, int(vh * k)), unsafe=False)
            sfc = cairo.ImageSurface.create_from_png(io.BytesIO(png))
    except Exception as e:
        print("gambar svg gagal:", str(e)[:200], file=sys.stderr)
    _svg_cache[key] = sfc; return sfc


def gambar(c, g, el, t, box):
    cx, cy, w, h = box
    p = prog_masuk(g, t, el["t0"])
    if p <= 0: return
    lab = el.get("label")
    sfc = svg_surface(el.get("svg", ""), w * 0.96, (h - (90 if lab else 0)) * 0.96)
    if sfc is None: return draw_ikon(c, g, el.get("cadangan", "bintang"), cx, cy, min(w, h) * 0.55, t=t)
    iw, ih = sfc.get_width(), sfc.get_height(); u = t - el["t0"]
    masuk = el.get("masuk", "muncul")
    sc = 0.6 + 0.4 * g.masuk(p) if masuk in ("muncul", "pop") else 1.0
    dx = {"kiri": -1, "kanan": 1}.get(masuk, 0) * 300 * (1 - g.masuk(p)); dy = 160 * (1 - g.masuk(p)) if masuk == "naik" else 0
    gerak = el.get("gerak", "napas"); rot = 0.0; bob = 0.0
    if gerak == "goyang": rot = 0.035 * math.sin(u * 2.2)
    elif gerak == "napas": sc *= 1 + 0.018 * math.sin(u * 2.4)
    elif gerak == "melayang": bob = 10 * math.sin(u * 1.8)
    elif gerak == "putar": rot = u * 0.35
    zoom = 1 + 0.05 * clamp(u / 6) if el.get("zoom", True) else 1
    c.save(); c.translate(cx + dx, cy - (45 if lab else 0) + dy + bob); c.rotate(rot); c.scale(sc * zoom, sc * zoom)
    c.set_source_surface(sfc, -iw / 2, -ih / 2); c.paint_with_alpha(min(1.0, p * 2.5)); c.restore()
    if lab: masuk_teks(c, g, g.T(lab), cx, cy + h / 2 - 30, 58, g.ink, t, el["t0"] + 0.2, fam=g.fbody, maxw=w)



# ---------------------------------------------------------------- real illustrations, flags and maps (free assets, see engine/aset.py)
_ilus_cache = {}


def _ilus(path, size):
    key = (path, int(size))
    if key not in _ilus_cache:
        sfc = None
        try:
            import cairosvg, io
            png = cairosvg.svg2png(url=path, output_width=int(size), unsafe=False)
            sfc = cairo.ImageSurface.create_from_png(io.BytesIO(png))
        except Exception as e:
            print("ilustrasi gagal:", path, str(e)[:160], file=sys.stderr)
        _ilus_cache[key] = sfc
    return _ilus_cache[key]


_bayang_cache = {}


def _bayang(path, size):
    """soft drop-shadow silhouette of an illustration (blurred alpha), cached"""
    key = (path, int(size))
    if key not in _bayang_cache:
        sh = None
        src = _ilus(path, size)
        if src is not None:
            import numpy as np, cv2
            iw, ih = src.get_width(), src.get_height(); pad = int(size * 0.12)
            al = np.ndarray((ih, src.get_stride() // 4, 4), np.uint8, src.get_data())[:, :iw, 3]
            big = np.zeros((ih + 2 * pad, iw + 2 * pad), np.uint8); big[pad:pad + ih, pad:pad + iw] = al
            big = cv2.GaussianBlur(big, (0, 0), max(2, size * 0.035))
            sh = cairo.ImageSurface(cairo.FORMAT_ARGB32, big.shape[1], big.shape[0])
            arr = np.ndarray((big.shape[0], sh.get_stride() // 4, 4), np.uint8, sh.get_data())
            arr[:] = 0; arr[:, :big.shape[1], 3] = big; sh.mark_dirty()
        _bayang_cache[key] = sh
    return _bayang_cache[key]


def _pahlawan(c, g, path, sfc, x, y, k=1.0, rot=0.0, alpha=1.0, size=None, glow=True, lantai=True):
    """draw an illustration as the lit hero of the frame: back glow, contact shadow, soft drop shadow, then the art"""
    iw, ih = sfc.get_width(), sfc.get_height(); w2, h2 = iw * k, ih * k
    if glow and getattr(g, "sinema", False):
        gr = cairo.RadialGradient(x, y, 0, x, y, max(w2, h2) * 0.75)
        gr.add_color_stop_rgba(0, *mix(g.bg2, (1, 1, 1), 0.35), 0.35 * alpha); gr.add_color_stop_rgba(1, *g.bg2, 0)
        c.set_source(gr); c.arc(x, y, max(w2, h2) * 0.75, 0, 2 * math.pi); c.fill()
    if lantai:
        fy = y + h2 * 0.48
        c.save(); c.translate(x, fy); c.scale(1, 0.16)
        gr = cairo.RadialGradient(0, 0, 0, 0, 0, w2 * 0.5)
        gr.add_color_stop_rgba(0, 0, 0, 0, 0.45 * alpha); gr.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(gr); c.arc(0, 0, w2 * 0.5, 0, 2 * math.pi); c.fill(); c.restore()
    sh = _bayang(path, size or iw)
    if sh is not None:
        sw, shh = sh.get_width(), sh.get_height()
        c.save(); c.translate(x + w2 * 0.03, y + h2 * 0.05); c.rotate(rot); c.scale(k, k)
        c.set_source_surface(sh, -sw / 2, -shh / 2); c.paint_with_alpha(0.5 * alpha); c.restore()
    _tempel(c, sfc, x, y, k, rot, alpha)


IKON_EMOJI = {"jam": "alarm clock", "kalender": "calendar", "uang": "money bag", "koin": "coin", "dompet": "purse", "hati": "red heart", "bintang": "star",
              "centang": "check mark button", "silang": "cross mark", "hp": "mobile phone", "rumah": "house", "lampu": "light bulb", "api": "fire",
              "bumi": "globe showing asia australia", "buku": "books", "naik": "chart increasing", "turun": "chart decreasing", "cangkir": "hot beverage",
              "makanan": "pot of food", "mobil": "automobile", "pesawat": "airplane", "otak": "brain", "peringatan": "warning", "hadiah": "wrapped gift",
              "keranjang": "shopping cart", "gembok": "locked", "jam_pasir": "hourglass done", "tetes": "droplet", "daun": "herb", "matahari": "sun",
              "bulan": "crescent moon", "orang": "person standing", "target": "direct hit", "kunci": "key", "tanya": "red question mark"}
WAJAH = {"neutral": "slightly smiling face", "happy": "grinning face with big eyes", "sad": "pensive face", "tired": "tired face", "confused": "confused face",
         "shock": "astonished face", "angry": "angry face", "wink": "winking face"}
POSE_EMOJI = {"think": "thinking face", "walk": "person walking", "celebrate": "party popper", "fist": "flexed biceps", "wave": "waving hand"}


def _tempel(c, sfc, x, y, k=1.0, rot=0.0, alpha=1.0):
    iw, ih = sfc.get_width(), sfc.get_height()
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(k, k); c.set_source_surface(sfc, -iw / 2, -ih / 2); c.paint_with_alpha(alpha); c.restore()


def benda(c, g, el, t, box):
    """real flat illustration(s): one big subject, N copies in a grid (counts, with some crossed out), or a size comparison row"""
    from engine import aset as A
    cx, cy, w, h = box
    p = prog_masuk(g, t, el["t0"])
    if p <= 0: return
    u = t - el["t0"]
    items = el.get("items") or [{"emoji": el.get("emoji") or el.get("nama"), "label": None}]
    lab = el.get("label"); hh = h - (100 if lab else 0)
    n = max(1, min(int(el.get("jumlah", 1) or 1), 120)); coret = int(el.get("coret", 0) or 0)
    if len(items) == 1 and n > 1:
        path = A.cari_emoji(items[0].get("emoji") or items[0].get("nama"))
        cols = n if n <= 3 else 2 if n == 4 else 3 if n <= 9 else max(1, round(math.sqrt(n * w / hh))); rows = math.ceil(n / cols); cell = min(w / cols, hh / rows)
        sfc = _ilus(path, cell * 0.86) if path else None
        x0 = cx - cell * cols / 2 + cell / 2; y0 = cy - (100 if lab else 0) / 2 - cell * rows / 2 + cell / 2
        lama = min(1.6, 0.06 * n)
        for i in range(n):
            ti = el["t0"] + lama * i / n; q = prog_masuk(g, t, ti)
            if q <= 0: break
            sisa = n - (rows - 1) * cols; geser = (cols - sisa) * cell / 2 if i // cols == rows - 1 else 0   # centre the last row
            x = x0 + (i % cols) * cell + geser; y = y0 + (i // cols) * cell; mati = i >= n - coret and t > el["t0"] + lama + 0.4
            if sfc: _pahlawan(c, g, path, sfc, x, y, 0.5 + 0.5 * g.masuk(q), alpha=0.35 if mati else 1.0, size=cell * 0.86, glow=False, lantai=False)
            else: draw_ikon(c, g, "bintang", x, y, cell * 0.7, t=t)
            if mati:
                c.set_source_rgb(0.9, 0.2, 0.2); c.set_line_width(max(4, cell * 0.08)); d = cell * 0.3
                c.move_to(x - d, y - d); c.line_to(x + d, y + d); c.move_to(x + d, y - d); c.line_to(x - d, y + d); c.stroke()
    elif len(items) > 1:
        k = len(items); sk = [float(it.get("skala", 1) or 1) for it in items]; mx = max(sk)
        base = cy - (100 if lab else 0) / 2 + hh / 2 - 70
        # true-to-scale heights: the biggest item fills the height, others shrink by their real ratio (never below 18%)
        tinggi = [max(hh * 0.18, (hh - 150) * s / mx) for s in sk]
        lebar_ = [min(tg, w / k * 0.95) for tg in tinggi]; gap = max(10, (w - sum(lebar_)) / (k + 1))
        x = cx - w / 2 + gap
        for i, it in enumerate(items):
            q = prog_masuk(g, t, el["t0"] + 0.25 * i)
            xm = x + lebar_[i] / 2; x += lebar_[i] + gap
            if q <= 0: continue
            path = A.cari_emoji(it.get("emoji") or it.get("nama")) or (A.bendera(it["negara"]) if it.get("negara") else None)
            sfc = _ilus(path, max(24, tinggi[i])) if path else None
            if sfc: _pahlawan(c, g, path, sfc, xm, base - sfc.get_height() / 2 * g.masuk(q), g.masuk(q), size=max(24, tinggi[i]), glow=False)
            top = base - (sfc.get_height() if sfc else tinggi[i]) * g.masuk(q)
            if it.get("label"): teks(c, g, g.T(str(it["label"])), xm, top - 24, 52, g.acc if i == sk.index(mx) else g.ink, fam=g.ftitle, alpha=min(1, q * 2), maxw=max(160, lebar_[i] + gap))
        c.set_source_rgba(*g.ink, 0.5); c.set_line_width(4); c.move_to(cx - w / 2 + 20, base + 8); c.line_to(cx + w / 2 - 20, base + 8); c.stroke()
    else:
        it = items[0]; path = A.cari_emoji(it.get("emoji") or it.get("nama"))
        if not path: return draw_ikon(c, g, el.get("cadangan", "bintang"), cx, cy, min(w, h) * 0.55, t=t)
        size = min(w, hh) * float(el.get("skala", 0.86 if getattr(g, "sinema", False) else 0.82)); sfc = _ilus(path, size)
        if not sfc: return
        sc = 0.6 + 0.4 * g.masuk(p); rot = 0.0; bob = 0.0; gerak = el.get("gerak", "napas")
        if gerak == "goyang": rot = 0.04 * math.sin(u * 2.2)
        elif gerak == "napas": sc *= 1 + 0.02 * math.sin(u * 2.4)
        elif gerak == "melayang": bob = 12 * math.sin(u * 1.8)
        elif gerak == "putar": rot = u * 0.4
        dx = {"kiri": -1, "kanan": 1}.get(el.get("masuk"), 0) * 300 * (1 - g.masuk(p))
        _pahlawan(c, g, path, sfc, cx + dx, cy - (50 if lab else 0) + bob, sc, rot, min(1.0, p * 2.5), size=size)
    if lab: masuk_teks(c, g, g.T(lab), cx, cy + h / 2 - 30, 60, g.ink, t, el["t0"] + 0.3, fam=g.fbody, maxw=w)


def bendera(c, g, el, t, box):
    """waving country flag (flag-icons, MIT)"""
    from engine import aset as A
    cx, cy, w, h = box
    p = prog_masuk(g, t, el["t0"])
    if p <= 0: return
    negara = el.get("negara") or []; negara = [negara] if isinstance(negara, str) else negara
    k = max(1, len(negara)); lab = el.get("label")
    fw = min(w / k * 0.85, (h - (100 if lab else 0)) * 1.2); u = t - el["t0"]
    for i, ng in enumerate(negara):
        q = prog_masuk(g, t, el["t0"] + 0.2 * i)
        path = A.bendera(ng)
        if q <= 0 or not path: continue
        sfc = _ilus(path, fw)
        if not sfc: continue
        iw, ih = sfc.get_width(), sfc.get_height(); x0 = cx - w / 2 + w / k * (i + 0.5) - iw / 2; y0 = cy - (50 if lab else 0) - ih / 2
        strips = 24; sw = iw / strips; a = min(1.0, q * 2.5)
        c.save(); rrect(c, x0 - 6, y0 - 26, iw + 12, ih + 52, 10); c.clip()
        for s in range(strips):   # waving: each vertical strip shifted on a travelling sine
            off = math.sin(u * 4.2 - s * 0.45) * 14 * (s / strips)
            c.save(); c.rectangle(x0 + s * sw, y0 + off - 2, sw + 1, ih + 4); c.clip()
            c.set_source_surface(sfc, x0, y0 + off); c.paint_with_alpha(a); c.restore()
        c.restore()
        if k > 1 or not lab:
            nm = ng if isinstance(ng, str) else ""
            n = A.cari_negara(nm)
            teks(c, g, g.T((n or {}).get("label") or nm), x0 + iw / 2, y0 + ih + 70, 48, g.ink, fam=g.fbody, alpha=a, maxw=w / k)
    if lab: masuk_teks(c, g, g.T(lab), cx, cy + h / 2 - 30, 60, g.ink, t, el["t0"] + 0.3, fam=g.fbody, maxw=w)


_foto_asli_cache = {}


def _foto_cover(path, w, h):
    """photo resized + centre-cropped to exactly w x h, as a cairo surface (cached)"""
    key = (path, int(w), int(h))
    if key not in _foto_asli_cache:
        sfc = None
        try:
            import numpy as np, cv2
            im = cv2.imread(path, cv2.IMREAD_COLOR)
            ih, iw = im.shape[:2]; k = max(w / iw, h / ih)
            im = cv2.resize(im, (max(int(w), int(iw * k + 0.5)), max(int(h), int(ih * k + 0.5))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            y0 = (im.shape[0] - int(h)) // 2; x0 = (im.shape[1] - int(w)) // 2; im = im[y0:y0 + int(h), x0:x0 + int(w)]
            sfc = cairo.ImageSurface(cairo.FORMAT_RGB24, int(w), int(h))
            arr = np.ndarray((int(h), sfc.get_stride() // 4, 4), np.uint8, sfc.get_data())
            arr[:, :int(w), :3] = im; arr[:, :, 3] = 255; sfc.mark_dirty()
        except Exception as e:
            print("foto asli gagal:", path, str(e)[:120], file=sys.stderr)
        _foto_asli_cache[key] = sfc
    return _foto_asli_cache[key]


def foto_asli(c, g, el, t, box):
    """real free-to-use photo: 'kartu' = rounded photo card with shadow; 'penuh' = full-screen photo behind the text"""
    cx, cy, w, h = box
    p = prog_masuk(g, t, el["t0"])
    if p <= 0 or not el.get("_path"): return
    u = t - el["t0"]; a = min(1.0, p * 2.2); zoom = 1.0 + 0.08 * clamp(u / 6)
    if el.get("tampil") == "penuh":
        sfc = _foto_cover(el["_path"], W, H)
        if sfc is None: return
        c.save(); c.translate(W / 2, H * 0.45); c.scale(zoom, zoom); c.translate(-W / 2, -H * 0.45)
        c.set_source_surface(sfc, 0, 0); c.paint_with_alpha(a); c.restore()
        for y0, y1, a0, a1 in ((0, H * 0.4, 0.62, 0.0), (H * 0.55, H, 0.0, 0.82)):   # darken top and bottom so titles and subtitles read
            gr = cairo.LinearGradient(0, y0, 0, y1)
            gr.add_color_stop_rgba(0, *mix(g.bg, (0, 0, 0), 0.6), a0 * a); gr.add_color_stop_rgba(1, *mix(g.bg, (0, 0, 0), 0.6), a1 * a)
            c.rectangle(0, y0, W, y1 - y0); c.set_source(gr); c.fill()
        return
    lab = el.get("label"); bw = min(W - 80, w * 1.2); bh = (h - (110 if lab else 0)) * 0.98
    sfc = _foto_cover(el["_path"], bw, bh)
    if sfc is None: return
    k = 0.85 + 0.15 * g.masuk(p); rot = -0.04 * (1 - g.masuk(p)); yc = cy - (55 if lab else 0)
    c.save(); c.translate(cx, yc); c.rotate(rot); c.scale(k, k)
    for i in range(6):   # soft shadow
        rrect(c, -bw / 2 - 6 + i * 2, -bh / 2 + 18 + i * 3, bw + 12 - i * 4, bh, 40); c.set_source_rgba(0, 0, 0, 0.07 * a); c.fill()
    rrect(c, -bw / 2 - 6, -bh / 2 - 6, bw + 12, bh + 12, 40); c.set_source_rgba(1, 1, 1, 0.92 * a); c.fill()
    rrect(c, -bw / 2, -bh / 2, bw, bh, 34); c.clip()
    c.scale(zoom, zoom); c.set_source_surface(sfc, -bw / 2, -bh / 2); c.paint_with_alpha(a)
    c.restore()
    if lab:
        q = prog_masuk(g, t, el["t0"] + 0.3)
        if q > 0:
            s = g.T(lab); font(c, g.fbody, 54); tw = min(lebar(c, s), w - 80)
            ly = yc + bh / 2 * k + 70
            rrect(c, cx - tw / 2 - 30, ly - 50, tw + 60, 74, 37); c.set_source_rgba(0.97, 0.97, 0.96, min(1, q * 2)); c.fill()
            teks(c, g, s, cx, ly, 54, mix(g.acc, (0, 0, 0), 0.55), fam=g.fbody, alpha=min(1, q * 2), maxw=w - 80)


def peta(c, g, el, t, box):
    from . import peta as PT
    try: PT.gambar(c, g, el, t, box)
    except Exception as e: print("peta gagal:", str(e)[:200], file=sys.stderr)


DRAW = {"judul": judul, "sorot": sorot, "harga": harga, "angka": angka, "hitung": hitung, "tokoh": tokoh, "ikon": ikon, "grafik": grafik,
        "batang": batang, "daftar": daftar, "versus": versus, "kutipan": kutipan, "foto": foto, "progres": progres,
        "kerumunan": kerumunan, "linimasa": linimasa, "stempel": stempel, "gambar": gambar,
        "benda": benda, "bendera": bendera, "peta": peta, "foto_asli": foto_asli}
JENIS = list(DRAW)
