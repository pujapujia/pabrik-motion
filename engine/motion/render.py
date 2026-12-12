"""Compose and render a job folder into MP4 (no audio).
Job folder needs: plan.json (lines + adegan), waktu.json (words with times), kartu.json (style card).
Run one frame range:  python -m engine.motion.render JOB A B  > raw BGRA frames on stdout."""
import json, math, os, re, subprocess, sys, time
import cairocffi as cairo
from .kanvas import W, H, FPS, CAP_Y, SINEMA, Gaya, teks, font, lebar, rrect, isi, mix, clamp, ease, fit_size, prog_masuk
from . import latar, elemen as E, tempat as TP, gaya_gambar as GG, atmosfer as AT
import numpy as np
import cv2

TRANS_D = 0.26


def norm(s): return re.sub(r"[^0-9a-z]", "", s.lower())


def _find_word(words, start_i, cue, after_t=-1):
    if not cue: return None
    key = norm(str(cue).split()[0])
    if not key: return None
    for i in range(start_i, len(words)):
        if words[i]["s"] + 0.01 >= after_t and norm(words[i]["w"]).startswith(key[:max(3, len(key))]):
            return i
    for i in range(start_i, len(words)):
        if key[:4] and key[:4] in norm(words[i]["w"]): return i
    return None


def siapkan_foto(job, progress=None):
    """find + download the free photos the plan asks for (once, before the parallel render). A photo that cannot be found
    becomes an illustration (benda) so the scene never ends up empty."""
    pp = os.path.join(job, "plan.json"); plan = json.load(open(pp))
    try:
        from engine import aset as A
        for a in plan.get("adegan", []):
            for e in a.get("elemen", []):
                nm = e.get("emoji") or e.get("nama")
                if e.get("jenis") == "benda" and not e.get("items") and int(e.get("jumlah", 1) or 1) <= 1 and nm and not A.cari_emoji(nm):
                    e.update(jenis="foto_asli", cari=str(nm), emoji="", tampil=e.get("tampil", "kartu"))   # a photo query put in the wrong place
    except Exception as ex: print("cek benda:", ex, file=sys.stderr)
    els = [e for a in plan.get("adegan", []) for e in a.get("elemen", []) if e.get("jenis") == "foto_asli" and not e.get("_path")]
    if not els: return
    from engine import foto as F
    pakai = set(); kredit = []
    for i, e in enumerate(els):
        if progress: progress(f"🖼️ Cari foto asli {i + 1}/{len(els)}: {e.get('cari', '')[:40]}")
        path = None
        try: path = F.cari(e.get("cari") or e.get("label") or "", "tall" if e.get("tampil") == "penuh" else "", pakai)
        except Exception as ex: print("foto:", ex, file=sys.stderr)
        if path:
            e["_path"] = path; kredit.append(dict(F.info(path), file=os.path.basename(path)))
        else:
            e["jenis"] = "benda"; e["emoji"] = e.get("emoji") or e.get("cadangan") or "🔍"
    json.dump(plan, open(pp, "w"), ensure_ascii=False, indent=1)
    if kredit: json.dump(kredit, open(os.path.join(job, "sumber_foto.json"), "w"), ensure_ascii=False, indent=1)


def bangun(job):
    plan = json.load(open(os.path.join(job, "plan.json")))
    wkt = json.load(open(os.path.join(job, "waktu.json")))
    kartu = json.load(open(os.path.join(job, "kartu.json")))
    words = wkt["words"]; dur = float(wkt["durasi"])
    for w in words:
        ln = plan.get("lines", [])[w["line"]] if w["line"] < len(plan.get("lines", [])) else {}
        if ln.get("speaker"): w["spk"] = ln["speaker"]
    end = max(dur, words[-1]["e"] if words else 1) + 0.8
    first_word_of_line = {}
    for i, w in enumerate(words): first_word_of_line.setdefault(w["line"], i)
    adegan = sorted(plan.get("adegan", []), key=lambda a: int(a.get("dari_baris", 0)))
    if not adegan: adegan = [{"dari_baris": 0, "elemen": [{"jenis": "judul", "text": plan.get("judul", "")}]}]
    scenes = []; sfx = []
    for k, a in enumerate(adegan):
        li = int(a.get("dari_baris", 0)); wi = first_word_of_line.get(li, len(words) - 1)
        st = 0.0 if k == 0 else max(0.0, words[wi]["s"] - 0.12)
        scenes.append({"start": st, "wi": wi, "a": a})
    for k, sc in enumerate(scenes):
        sc["end"] = scenes[k + 1]["start"] if k + 1 < len(scenes) else end
        els = []
        for j, el in enumerate(sc["a"].get("elemen", [])[:6]):
            el = dict(el); jn = el.get("jenis")
            if jn not in E.DRAW: continue
            i = _find_word(words, sc["wi"], el.get("cue"))
            t0 = words[i]["s"] - 0.05 if i is not None else sc["start"] + 0.12 * j
            if k == 0 and j == 0: t0 = -1.0          # hook: frame 0 already shows the first element
            el["t0"] = max(t0, sc["start"] if k else -1.0)
            if el["t0"] >= sc["end"]: el["t0"] = sc["start"] + 0.1
            if jn == "foto_asli" and el.get("tampil") == "penuh": el["t0"] = sc["start"] - 0.2 if k else -1.0   # full-screen photo is there at the cut
            if jn in ("daftar", "linimasa") and el.get("cues"):
                ts = []
                for cq in el["cues"]:
                    ii = _find_word(words, sc["wi"], cq); ts.append(words[ii]["s"] - 0.05 if ii is not None else None)
                last = el["t0"]; out = []
                for tt in ts:
                    tt = tt if tt is not None and tt >= last else last + 0.6; out.append(tt); last = tt
                el["t_items"] = out
            if jn == "kerumunan" and el.get("cue_berhenti"):
                ii = _find_word(words, sc["wi"], el["cue_berhenti"]); el["t_berhenti"] = words[ii]["s"] if ii is not None else el["t0"] + 1.5
            if jn == "grafik" and "lama" not in el:
                el["lama"] = clamp(sc["end"] - el["t0"] - 0.6, 1.0, 4.0)
            if jn == "foto" and el.get("src"):
                for ext in ("", ".png", ".jpg", ".jpeg", ".webp"):
                    p = os.path.join(job, el["src"] + ext)
                    if os.path.isfile(p): el["_path"] = p; break
                nb = os.path.join(job, el["src"] + "_nobg.png")
                if os.path.isfile(nb): el["_path"] = nb; el["_transparan"] = True
            bunyi = el.get("sfx") or {"sorot": "pop", "stempel": "kejut", "angka": "ding", "ikon": "pop", "harga": "ding", "gambar": "tap", "foto_asli": "wus", "benda": "pop", "bendera": "tap", "peta": "naik",
                                       "grafik": "naik", "hitung": "naik", "batang": "naik"}.get(jn)
            if bunyi and bunyi != "tanpa" and el["t0"] > 0: sfx.append([round(el["t0"], 3), bunyi])
            if jn == "hitung" and el.get("sfx") in (None, "naik"): sfx.append([round(el["t0"] + float(el.get("lama", 1.4)), 3), "ding"])
            if jn in ("daftar", "linimasa"):
                for tt in el.get("t_items", []): sfx.append([round(tt, 3), "tik"])
            els.append(el)
        sc["els"] = els
        if k: sfx.append([round(sc["start"], 3), "wus"])
    return {"plan": plan, "words": words, "kartu": kartu, "scenes": scenes, "end": end, "sfx": sfx,
            "chunks": chunks(words, "sinema" if SINEMA else kartu.get("subtitle", "besar"))}


def chunks(words, style):
    lim = {"karaoke": (6, 30), "bar": (5, 30), "kotak": (3, 18), "besar": (3, 18), "satu_kata": (1, 99), "sinema": (4, 24)}.get(style, (3, 18))
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and (words[cur[0]]["line"] != w["line"] or len(cur) >= lim[0] or sum(len(words[j]["w"]) + 1 for j in cur) + len(w["w"]) > lim[1]):
            out.append(cur); cur = []
        cur.append(i)
    if cur: out.append(cur)
    res = []
    for k, ch in enumerate(out):
        st = words[ch[0]]["s"]; nxt = words[out[k + 1][0]]["s"] if k + 1 < len(out) else 1e9
        res.append([st, min(nxt, words[ch[-1]]["e"] + 0.7), ch])
    return res


# ---------------------------------------------------------------- layout
VARIAN = {"judul_atas": ["atas", "kiri"], "penuh": ["atas", "bawah"], "kartu": ["atas", "kiri"], "bingkai": ["atas", "bawah"],
          "kiri": ["kiri", "bawah"], "bawah": ["bawah", "atas"], "miring": ["miring", "kiri"]}


def varian_adegan(g, k):
    vs = VARIAN.get(g.k.get("layout", "judul_atas"), ["atas"])
    return vs[(k + g.seed) % len(vs)]


def layout(c, g, sc, t, k=0, bagian="semua"):
    g._skip_teks = bagian == "gambar"
    els = sc["els"]; L = g.k.get("layout", "judul_atas"); V = varian_adegan(g, k)
    atas = [e for e in els if e["jenis"] in E.ATAS]; ov = [e for e in els if e["jenis"] in E.OVERLAY]
    mid = [e for e in els if e["jenis"] not in E.ATAS and e["jenis"] not in E.OVERLAY and not (e["jenis"] == "foto_asli" and e.get("tampil") == "penuh")]
    if bagian != "teks":
        for e in els:
            if e["jenis"] == "foto_asli" and e.get("tampil") == "penuh": E.foto_asli(c, g, e, t, (W / 2, H / 2, W, H))
    cx = 520
    # ---- title block position by variant
    if V == "bawah":
        y = 1010 if mid else 300
    else:
        y = 300 if L != "bingkai" else 330
    tx, anchor, rot, tw = (90, "l", 0.0, 760) if V == "kiri" else (cx, "c", (-0.05 if V == "miring" else 0.0), 820)
    y0 = y

    def blok_atas(yy):
        for e in atas:
            if L == "penuh" and e["jenis"] == "judul": e = dict(e, ukuran="sedang" if e.get("ukuran", "besar") == "besar" else e.get("ukuran"))
            if V == "bawah" and e["jenis"] == "judul": e = dict(e, ukuran="sedang" if e.get("ukuran", "besar") == "besar" else e.get("ukuran"))
            if e["jenis"] == "judul":
                used = E.judul(c, g, dict(e, _anchor=anchor, _rot=rot), t, (tx, yy + 60, tw, 0)); yy += used + 16
            else:
                bx = tx + (200 if anchor == "l" else 0)
                used = E.DRAW[e["jenis"]](c, g, e, t, (bx, yy, tw, 0)); yy += used + 10
        return yy
    if atas and bagian != "teks" and g.k.get("judul") not in ("stiker", "kotak") and not g.sinema:   # readable plate behind the title (sticker/box titles carry their own)
        skip = g._skip_teks; g._skip_teks = True; y_end = blok_atas(y); g._skip_teks = skip
        a0 = clamp(prog_masuk(g, t, atas[0]["t0"]) * 3)
        if a0 > 0:
            px = 50 if anchor == "l" else tx - tw / 2 - 40; pw = tw + 80 if anchor == "c" else W - 100
            rrect(c, px, y0 + 4, pw, y_end - y0 + 22, 30); c.set_source_rgba(*g.bg, 0.78 * a0); c.fill()
    if bagian == "gambar":
        skip = g._skip_teks; g._skip_teks = True; y = blok_atas(y); g._skip_teks = skip
    else:
        y = blok_atas(y)
    if V == "bawah":
        top, bot = 330, 990
    else:
        top = max(y + 40, 560 if L != "penuh" else 470); bot = 1290
    g._skip_teks = False
    if bagian == "teks": return
    if L == "kartu" and mid:
        rrect(c, 70, top - 20, 900, bot - top + 40, 40); isi(c, g, g.panel, alpha=0.92)
    boxes = []; hh = bot - top
    mx = cx + (60 if V == "kiri" else 0); mw = 760 if V == "kiri" else 800
    if len(mid) == 1:
        boxes = [(mx, top + hh / 2, mw, hh)]
    elif len(mid) >= 2 and all(e["jenis"] == "tokoh" for e in mid):
        n = len(mid); bwid = 860 / n
        for i, e in enumerate(mid):
            if "hadap" not in e: e["hadap"] = "kanan" if i < n / 2 else "kiri"
        boxes = [(cx - 430 + bwid * (i + 0.5), top + hh / 2, bwid, hh * (1.0 if n == 2 else 0.9)) for i in range(n)]
    elif len(mid) == 2:
        ti = [i for i, e in enumerate(mid) if e["jenis"] in ("tokoh",)]
        if ti:
            i = ti[0]; boxes = [None, None]; flip = (k + g.seed) % 2 == 1   # character left or right, alternating
            left, right = (mx - 220, top + hh / 2, 400, hh), (mx + 200, top + hh / 2 - 40, 440, hh * 0.7)
            if flip: left, right = (mx + 220, top + hh / 2, 400, hh), (mx - 200, top + hh / 2 - 40, 440, hh * 0.7)
            boxes[i] = left; boxes[1 - i] = right
        else:
            boxes = [(mx, top + hh * 0.27, mw, hh * 0.5), (mx, top + hh * 0.76, mw, hh * 0.46)]
    elif len(mid) >= 3:
        boxes = [(mx, top + hh * 0.28, mw, hh * 0.52)] + [(mx - 200 + 400 * (i % 2), top + hh * 0.77, 390, hh * 0.44) for i in range(len(mid) - 1)]
    for e, b in zip(mid, boxes):
        try: E.DRAW[e["jenis"]](c, g, e, t, b)
        except Exception as ex: print("elemen", e.get("jenis"), ex, file=sys.stderr)
    for e in ov:
        E.stempel(c, g, e, t, (cx, top + hh * 0.45, 800, hh))


def kamera(c, g, sc, t, k):
    mode = g.k.get("kamera", "diam")
    if g.sinema and mode not in ("dorong", "parallax"): mode = "dorong"
    into = t - sc["start"]; dur = max(0.5, sc["end"] - sc["start"]); p = min(1.0, into / dur)
    if mode == "dorong":
        z = 1.0 + 0.06 * p; c.translate(W / 2, H * 0.45); c.scale(z, z); c.translate(-W / 2, -H * 0.45)
    elif mode == "geser":
        z = 1.05; d = 1 if k % 2 == 0 else -1
        c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2 + d * (30 - 60 * p), -H / 2)
    elif mode == "goyang":
        z = 1.03; c.translate(W / 2, H / 2); c.scale(z, z); c.rotate(0.006 * math.sin(t * 1.1))
        c.translate(-W / 2 + 7 * math.sin(t * 1.7), -H / 2 + 6 * math.cos(t * 1.3))


def frame_bingkai(c, g):
    c.set_source_rgba(*g.ink, 0.5); c.set_line_width(4); rrect(c, 46, 140, W - 92, H - 520, 24); c.stroke()
    for (x, y) in ((46, 140), (W - 46, 140)):
        c.new_path(); c.arc(x, y, 10, 0, 2 * math.pi); c.set_source_rgb(*g.acc); c.fill()


# ---------------------------------------------------------------- captions
def caption_sinema(c, g, tl, t):
    """clean white subtitle with the spoken word in the accent colour, soft shadow, no box (max 2 lines)"""
    words = tl["words"]; cur = None
    for st, en, ch in tl["chunks"]:
        if st - 0.02 <= t < en: cur = (st, en, ch); break
    if not cur: return
    st, en, ch = cur; ws = [words[i] for i in ch]
    act = max([i for i, w in enumerate(ws) if w["s"] <= t + 0.03] or [0])
    fam = g.fbody; size = 84
    while True:
        font(c, fam, size); gap = size * 0.3; lines = [[]]; wsum = 0
        for i, w in enumerate(ws):
            ww = lebar(c, w["w"])
            if lines[-1] and wsum + gap + ww > 880: lines.append([]); wsum = 0
            lines[-1].append((i, ww)); wsum += ww + gap
        if len(lines) <= 2 or size < 50: break
        size -= 6
    p = clamp((t - st) / 0.14); lh = size * 1.2; y0 = CAP_Y - (len(lines) - 1) * lh / 2 + 30 * (1 - ease(p))
    for li, ln in enumerate(lines):
        tot = sum(ww for _, ww in ln) + size * 0.3 * (len(ln) - 1); x = 540 - tot / 2; y = y0 + li * lh
        for i, ww in ln:
            w = ws[i]; on = i == act; col = g.acc if on else (1, 1, 1)
            font(c, fam, size)
            for dx, dy, a in ((0, 6, 0.35), (0, 3, 0.45)):                      # soft drop shadow
                c.move_to(x + dx, y + dy); c.set_source_rgba(0, 0, 0, a * min(1, p * 2)); c.show_text(w["w"])
            c.move_to(x, y); c.text_path(w["w"]); c.set_source_rgba(0.03, 0.03, 0.05, 0.55 * min(1, p * 2)); c.set_line_width(5); c.set_line_join(1); c.stroke()
            c.move_to(x, y); c.set_source_rgba(*col, min(1, p * 2)); c.show_text(w["w"])
            x += ww + size * 0.3


def caption(c, g, tl, t):
    if g.sinema: return caption_sinema(c, g, tl, t)
    words = tl["words"]; style = g.k.get("subtitle", "besar")
    cur = None
    for st, en, ch in tl["chunks"]:
        if st - 0.02 <= t < en: cur = (st, en, ch); break
    if not cur: return
    st, en, ch = cur; ws = [words[i] for i in ch]
    spk = ws[0].get("spk"); cast = getattr(g, "cast", {}) or {}
    if spk and spk in cast:
        nmz = cast[spk].get("nama", spk).upper(); font(c, g.fbody, 40); tw = lebar(c, nmz)
        rrect(c, 520 - tw / 2 - 20, CAP_Y - 175, tw + 40, 54, 27); isi(c, g, g.acc)
        teks(c, g, nmz, 520, CAP_Y - 136, 40, g.on_acc, fam=g.fbody)
    act = max([i for i, w in enumerate(ws) if w["s"] <= t + 0.03] or [0])
    tx = lambda s: g.T(s) if style != "karaoke" else s
    if style == "satu_kata":
        w = ws[0]; p = clamp((t - w["s"]) / 0.12)
        size = fit_size(c, g.ftitle, tx(w["w"]), 128, 820); font(c, g.ftitle, size); ww = lebar(c, tx(w["w"]))
        rrect(c, 520 - ww / 2 - 34, CAP_Y - size * 0.95, ww + 68, size * 1.35, 26); c.set_source_rgba(*g.bg, 0.78); c.fill()
        _outline_text(c, g, tx(w["w"]), 520, CAP_Y, size, g.acc if len(w["w"]) > 5 else g.ink, g.ftitle, scale=0.8 + 0.2 * ease(p))
        return
    fam = g.ftitle if style in ("besar", "kotak") else g.fbody
    size = {"besar": 100, "kotak": 84, "karaoke": 62, "bar": 58}[style]
    # line breaking (max 2 lines)
    font(c, fam, size)
    while True:
        font(c, fam, size); gap = size * 0.28
        lines = [[]]; wsum = 0
        for i, w in enumerate(ws):
            ww = lebar(c, tx(w["w"]))
            if lines[-1] and wsum + gap + ww > 820: lines.append([]); wsum = 0
            lines[-1].append((i, ww)); wsum += ww + gap
        if len(lines) <= 2 or size < 44: break
        size -= 6
    p = clamp((t - st) / 0.16); sc = 0.88 + 0.12 * ease(p)
    lh = size * 1.18; y0 = CAP_Y - (len(lines) - 1) * lh / 2
    if style in ("besar", "karaoke"):
        mw = max(sum(ww for _, ww in ln) + size * 0.28 * (len(ln) - 1) for ln in lines)
        rrect(c, 520 - mw / 2 - 34, y0 - size * 0.95, mw + 68, len(lines) * lh + size * 0.35, 26); c.set_source_rgba(*g.bg, 0.78); c.fill()
    if style == "bar":
        bh = len(lines) * lh + 50
        rrect(c, 60, y0 - size - 20, 900, bh, 22); isi(c, g, mix(g.bg, (0, 0, 0), 0.55) if g.dark else mix(g.ink, g.bg, 0.05), alpha=0.85)
    for li, ln in enumerate(lines):
        tot = sum(ww for _, ww in ln) + size * 0.28 * (len(ln) - 1); x = 520 - tot / 2; y = y0 + li * lh
        for i, ww in ln:
            w = ws[i]; said = w["s"] <= t + 0.03; on = i == act
            col = g.acc if on else (g.ink if said or style in ("besar", "kotak") else g.dim)
            if style == "bar": col = g.acc if on else ((0.96, 0.96, 0.95) if g.dark or True else g.ink)
            if style == "kotak" and on:
                rrect(c, x - 14, y - size * 0.86, ww + 28, size * 1.1, 14); isi(c, g, g.acc); col = g.on_acc
            _outline_text(c, g, tx(w["w"]), x + ww / 2, y, size, col, fam, scale=sc if on else 1.0, outline=style != "kotak" or not on)
            x += ww + size * 0.28


def _outline_text(c, g, s, x, y, size, col, fam, scale=1.0, outline=True):
    font(c, fam, size); e = c.text_extents(s)
    c.save(); c.translate(x, y); c.scale(scale, scale)
    if outline:
        c.move_to(-e[4] / 2, 0); c.text_path(s)
        oc = (0.04, 0.04, 0.05) if (sum(col) / 3) > 0.5 else (1, 1, 1)
        c.set_source_rgba(*oc, 0.85); c.set_line_width(max(6, size * 0.12)); c.set_line_join(1); c.stroke()
    c.move_to(-e[4] / 2, 0); c.set_source_rgb(*col); c.show_text(s); c.restore()


# ---------------------------------------------------------------- frame
class Penggambar:
    def __init__(self, job):
        self.tl = bangun(job)
        self.g = Gaya(self.tl["kartu"], None)
        self.g.cast = self.tl["plan"].get("pemeran", {})
        ws = self.tl["words"]
        def pembicara(t, ws=ws):
            for w in ws:
                if w["s"] - 0.02 <= t <= w["e"] + 0.02: return w.get("spk")
            return None
        self.g.pembicara = pembicara
        self.bgkind = self.tl["kartu"].get("background", "glow")
        self._bg = {}
        self.gg = self.tl["kartu"].get("gaya_gambar"); self.hold = GG.held_fps(self.gg); self._last = None
        if self.g.sinema: self.gg = None; self.hold = None; self.bgkind = "atmos"

    def latar(self, kind):
        if kind not in self._bg and kind == "atmos": self._bg[kind] = AT.statis(self.g)
        if kind not in self._bg:
            self._bg[kind] = TP.gambar(self.g, kind, self.g.seed) if kind in TP.TEMPAT else latar.statis(self.g, kind)
        return self._bg[kind]

    def frame(self, n):
        t = n / FPS; g = self.g; tl = self.tl
        td = math.floor(t * self.hold) / self.hold if self.hold else t      # held drawings (cut-out, vintage...)
        nd = int(round(td * FPS))
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
        if self._last and self._last[0] == nd:
            np.ndarray((H, W, 4), np.uint8, s.get_data())[:] = self._last[1]
        else:
            self._scene(c, td, nd, "gambar" if self.gg else "semua")
            if self.gg:
                arr = np.ndarray((H, W, 4), np.uint8, s.get_data())
                half = cv2.resize(arr[..., :3], (W // 2, H // 2), interpolation=cv2.INTER_AREA)
                out = GG.terapkan(np.ascontiguousarray(half), self.gg, nd // max(1, int(FPS / (self.hold or FPS))), td, g.seed)
                arr[..., :3] = cv2.resize(out, (W, H), interpolation=cv2.INTER_LINEAR)
                s.mark_dirty(); self._scene(c, td, nd, "teks")      # titles/labels stay sharp on top of the art style
            self._last = (nd, np.ndarray((H, W, 4), np.uint8, s.get_data()).copy())
        caption(c, g, tl, t)
        return s

    def _scene(self, c, t, n, bagian="semua"):
        g = self.g; tl = self.tl
        k = max([i for i, sc in enumerate(tl["scenes"]) if t >= sc["start"]] or [0])
        sc = tl["scenes"][k]; into = t - sc["start"]
        kind = sc["a"].get("lokasi") if sc["a"].get("lokasi") in TP.TEMPAT and not g.sinema else self.bgkind
        if bagian != "teks": c.set_source_rgb(*g.bg); c.paint()
        par = g.k.get("kamera") == "parallax"
        if par:  # background drifts slower than the foreground: depth
            p = min(1.0, into / max(0.5, sc["end"] - sc["start"])); d = 1 if k % 2 == 0 else -1
            off = d * (50 - 100 * p)
            if bagian != "teks":
                c.save(); c.translate(W / 2, H / 2); c.scale(1.08, 1.08); c.translate(-W / 2 + off * 0.3, -H / 2)
                c.set_source_surface(self.latar(kind)); c.paint()
                if kind == "atmos": AT.animasi(c, g, t)
                elif kind not in TP.TEMPAT: latar.animasi(c, g, kind, t)
                c.restore()
            c.save(); c.translate(off, 0)
        else:
            c.save(); kamera(c, g, sc, t, k)
            if bagian != "teks":
                c.set_source_surface(self.latar(kind)); c.paint()
                if kind == "atmos": AT.animasi(c, g, t)
                elif kind not in TP.TEMPAT: latar.animasi(c, g, kind, t)
        tr = g.k.get("transisi", "zoom")
        if k > 0 and into < TRANS_D:
            p = ease(into / TRANS_D)
            c.save()
            if tr == "zoom": z = 1.07 - 0.07 * p; c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2)
            elif tr == "geser": c.translate(160 * (1 - p), 0)
            elif tr == "naik": c.translate(0, 110 * (1 - p))
            elif tr == "sapu": c.rectangle(0, 0, W * p, H); c.clip()
            elif tr == "lingkaran": c.arc(W / 2, H * 0.45, 1300 * p + 1, 0, 2 * math.pi); c.clip()
            c.push_group(); layout(c, g, sc, t, k, bagian); c.pop_group_to_source()
            c.paint_with_alpha(1.0 if tr in ("sapu", "lingkaran") else p); c.restore()
            if bagian != "teks":
                if tr == "kilat": c.set_source_rgba(1, 1, 1, 0.55 * (1 - p)); c.paint()
                if tr == "sapu": c.set_source_rgb(*g.acc); c.rectangle(W * p - 18, 0, 18, H); c.fill()
        else:
            layout(c, g, sc, t, k, bagian)
        c.restore()
        if g.k.get("layout") == "bingkai" and bagian != "teks": frame_bingkai(c, g)


def render_range(job, a, b, out):
    P = Penggambar(job)
    for n in range(a, b):
        s = P.frame(n)                      # keep the surface alive while its pixels are copied out
        s.flush(); out.write(bytes(s.get_data())); s.finish(); del s


def total_frames(job):
    tl = bangun(job); return int(math.ceil(tl["end"] * FPS)), tl


def render_video(job, out_mp4, workers=None, progress=None, cancel=None):
    job = os.path.abspath(job); out_mp4 = os.path.abspath(out_mp4)
    siapkan_foto(job, progress)
    n, tl = total_frames(job)
    json.dump({"sfx": tl["sfx"], "end": tl["end"]}, open(os.path.join(job, "timeline.json"), "w"))
    workers = workers or max(1, min(os.cpu_count() or 2, 8))
    step = int(math.ceil(n / workers)); procs = []; parts = []
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for i in range(workers):
        a, b = i * step, min(n, (i + 1) * step)
        if a >= b: break
        part = os.path.join(job, f"part{i}.mp4"); parts.append(part)
        r = subprocess.Popen([sys.executable, "-m", "engine.motion.render", job, str(a), str(b)], stdout=subprocess.PIPE, cwd=root)
        f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", part + ".tmp.mp4"], stdin=r.stdout)
        r.stdout.close(); procs.append((r, f, part))
    t0 = time.time()
    while any(f.poll() is None for _, f, _ in procs):
        if cancel and cancel():
            for r, f, _ in procs: r.kill(); f.kill()
            raise RuntimeError("Dibatalkan.")
        if progress: progress(f"🎞️ Render {n} frame dengan {len(procs)} proses… {int(time.time() - t0)} dtk")
        time.sleep(3)
    for r, f, part in procs:
        r.wait()
        if f.returncode != 0 or r.returncode != 0: raise RuntimeError("Render gagal (lihat log).")
        os.replace(part + ".tmp.mp4", part)
    lst = os.path.join(job, "parts.txt")
    open(lst, "w").write("".join(f"file '{os.path.basename(p)}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out_mp4], check=True, cwd=job)
    for p in parts: os.remove(p)
    return out_mp4, tl


def still(job, times, outdir):
    siapkan_foto(job); P = Penggambar(job); os.makedirs(outdir, exist_ok=True); out = []
    for t in times:
        p = os.path.join(outdir, f"t{t:05.1f}.png"); P.frame(int(t * FPS)).write_to_png(p); out.append(p)
    return out


if __name__ == "__main__":
    job, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    render_range(job, a, b, sys.stdout.buffer)
