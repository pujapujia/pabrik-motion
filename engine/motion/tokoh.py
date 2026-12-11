"""Original flat characters (no stickmen, no copyrighted characters).
person(...) draws a full character with clothes; mascots are rounded objects with a face.
Poses: idle walk tired shrug hold curl fist point think wave celebrate
Moods: neutral happy sad tired confused shock angry wink
Props: phone book cup money coin jar dumbbell calc bag letter"""
import math
from .kanvas import isi, garis, mix, rrect, hexrgb

POSES = ["idle", "walk", "tired", "shrug", "hold", "curl", "fist", "point", "think", "wave", "celebrate"]
MOODS = ["neutral", "happy", "sad", "tired", "confused", "shock", "angry", "wink"]
PROPS = ["phone", "book", "cup", "money", "coin", "jar", "dumbbell", "calc", "bag", "letter"]
SKINS = [(0.87, 0.66, 0.50), (0.78, 0.55, 0.38), (0.66, 0.45, 0.31), (0.93, 0.76, 0.62)]
HAIRS = [(0.15, 0.10, 0.08), (0.24, 0.15, 0.10), (0.08, 0.07, 0.07)]


def _limb(c, g, x, y, a1, l1, a2, l2, w, col):
    kx, ky = x + math.sin(a1) * l1, y + math.cos(a1) * l1
    ex, ey = kx + math.sin(a1 + a2) * l2, ky + math.cos(a1 + a2) * l2
    c.set_line_cap(1); c.set_line_join(1)
    if getattr(g, "siluet", False): col = g.siluet_col
    if getattr(g, "rubber", False):  # rubber-hose: one smooth bendy curve, thin limbs
        c.new_path(); c.move_to(x, y); c.curve_to(kx + (kx - x) * 0.3, ky + (ky - y) * 0.3, kx, ky, ex, ey)
        c.set_source_rgb(0.08, 0.07, 0.07); c.set_line_width(w * 0.55 + 6); c.stroke()
        c.new_path(); c.move_to(x, y); c.curve_to(kx + (kx - x) * 0.3, ky + (ky - y) * 0.3, kx, ky, ex, ey)
        c.set_source_rgb(*col); c.set_line_width(w * 0.55); c.stroke()
        return ex, ey
    if g.ilu in ("garis_tepi", "doodle"):
        c.new_path(); c.move_to(x, y); c.line_to(kx, ky); c.line_to(ex, ey)
        c.set_source_rgb(*g.outline); c.set_line_width(w + 10); c.stroke()
    c.new_path(); c.move_to(x, y); c.line_to(kx, ky); c.line_to(ex, ey)
    if g.ilu == "neon":
        c.set_source_rgba(*col, 0.3); c.set_line_width(w + 14); c.stroke_preserve()
    c.set_source_rgb(*col); c.set_line_width(w); c.stroke()
    return ex, ey


def _circle(c, g, x, y, r, col):
    c.new_path(); c.arc(x, y, r, 0, 2 * math.pi); isi(c, g, col)


def _angles(pose, t):
    # arms: a outward swing (+ away from body), e elbow bend; legs: h hip, k knee
    L = dict(lh=0.08, lk=0.0, rh=-0.08, rk=0.0, la=0.18, le=0.0, ra=0.18, re=0.0)
    bob = 0.0; head_dy = 0.0; tilt = 0.0
    if pose == "walk":
        ph = t * 2 * math.pi * 1.7; sw = math.sin(ph)
        L.update(lh=0.42 * sw, lk=-0.35 * max(0, -sw), rh=-0.42 * sw, rk=-0.35 * max(0, sw), la=0.12 - 0.4 * sw, le=-0.35, ra=0.12 + 0.4 * sw, re=-0.35)
        bob = -abs(math.cos(ph)) * 10
    elif pose == "tired": L.update(la=0.06, ra=0.06); head_dy = 16; tilt = 0.12
    elif pose == "shrug": L.update(la=0.95, le=1.65, ra=0.95, re=1.65)
    elif pose == "hold": L.update(ra=0.35, re=-1.9)
    elif pose == "curl": L.update(ra=0.3, re=-(1.0 + 1.0 * (0.5 + 0.5 * math.sin(t * 2 * math.pi * 1.1))))
    elif pose == "fist": L.update(ra=2.75, re=0.35, la=0.22)
    elif pose == "point": L.update(ra=1.45, re=0.15)
    elif pose == "think": L.update(ra=0.25, re=-2.55); tilt = -0.08
    elif pose == "wave": L.update(ra=2.4, re=0.5 + 0.35 * math.sin(t * 2 * math.pi * 2.2))
    elif pose == "celebrate":
        k = 0.15 * math.sin(t * 2 * math.pi * 2); L.update(la=2.6 + k, le=0.2, ra=2.6 - k, re=0.2); bob = -abs(math.sin(t * 2 * math.pi * 1.5)) * 18
    if pose != "walk": bob += math.sin(t * 2 * math.pi * 0.5) * 2.5  # breathing
    return L, bob, head_dy, tilt


def _face(c, g, mood, hair, t, blink_seed=0):
    c.set_source_rgb(*hair)
    blink = (t + blink_seed) % 3.7 < 0.12
    if mood == "tired" or blink:
        c.set_line_width(5); c.set_line_cap(1)
        for ex in (-21, 21): c.move_to(ex - 9, 12); c.line_to(ex + 9, 12); c.stroke()
    elif mood == "wink":
        c.save(); c.translate(-21, 10); c.scale(1, 1.3); c.arc(0, 0, 7, 0, 2 * math.pi); c.fill(); c.restore()
        c.set_line_width(5); c.move_to(12, 12); c.line_to(30, 10); c.stroke()
    else:
        r = 9 if mood == "shock" else 7
        for ex in (-21, 21):
            c.save(); c.translate(ex, 10); c.scale(1, 1.3); c.arc(0, 0, r, 0, 2 * math.pi); c.fill(); c.restore()
    c.set_line_width(5); c.set_line_cap(1)
    if mood in ("happy", "neutral", "wink"):
        c.new_path(); c.arc(0, 26, 16 if mood != "neutral" else 10, 0.2 * math.pi, 0.8 * math.pi); c.stroke()
    elif mood == "sad":
        c.new_path(); c.arc(0, 46, 12, 1.2 * math.pi, 1.8 * math.pi); c.stroke()
        c.move_to(-32, -4); c.line_to(-12, -10); c.stroke(); c.move_to(12, -10); c.line_to(32, -4); c.stroke()
    elif mood == "tired": c.move_to(-10, 38); c.line_to(10, 38); c.stroke()
    elif mood == "confused":
        c.move_to(-12, 38); c.curve_to(-4, 32, 4, 44, 12, 36); c.stroke()
        c.move_to(-32, -6); c.line_to(-12, -2); c.stroke(); c.move_to(12, -8); c.line_to(32, -14); c.stroke()
    elif mood == "shock": c.new_path(); c.arc(0, 38, 9, 0, 2 * math.pi); c.fill()
    elif mood == "angry":
        c.move_to(-12, 38); c.line_to(12, 38); c.stroke()
        c.move_to(-32, -10); c.line_to(-12, -2); c.stroke(); c.move_to(12, -2); c.line_to(32, -10); c.stroke()
    if mood not in ("angry", "sad"):
        c.set_source_rgba(1, 0.45, 0.4, 0.33); c.arc(-36, 26, 10, 0, 2 * math.pi); c.fill(); c.arc(36, 26, 10, 0, 2 * math.pi); c.fill()


PROPORSI = {"standar": dict(head=1.0, body=1.0, leg=1.0, bw=1.0, kotak=False),
            "chibi": dict(head=1.4, body=0.78, leg=0.7, bw=1.08, kotak=False),
            "ramping": dict(head=0.88, body=1.06, leg=1.22, bw=0.82, kotak=False),
            "kotak": dict(head=1.05, body=1.0, leg=0.95, bw=1.05, kotak=True)}


def person(c, g, x, y, s=1.0, pose="idle", t=0.0, mood="neutral", prop=None, variant="hoodie", alpha=1.0, face=1, top=None, seed=0):
    """y = ground under the feet. Height ~ 480*s px (depends on proportions)."""
    P = PROPORSI.get(g.k.get("proporsi", "standar"), PROPORSI["standar"])
    skin = SKINS[seed % len(SKINS)]; hair = HAIRS[seed % len(HAIRS)]
    if variant == "kakek": hair = (0.82, 0.82, 0.80)
    top = top or g.acc
    if variant == "kemeja": top = mix(g.ink, g.bg, 0.08) if g.dark else (0.97, 0.97, 0.98)
    top_d = mix(top, (0, 0, 0), 0.22)
    pants = mix(g.bg, (0.15, 0.2, 0.32), 0.75) if not g.dark else (0.22, 0.27, 0.36)
    if variant in ("rambut_panjang", "hijab"): pants = mix(top, (0.1, 0.1, 0.15), 0.6)
    shoe = (0.93, 0.92, 0.90) if variant != "kemeja" else (0.18, 0.12, 0.1)
    headk = P["head"] * (1.25 if variant == "anak" else 1.0)
    bodyk = P["body"] * (0.78 if variant == "anak" else 1.0)
    legk = P["leg"] * (0.85 if variant == "anak" else 1.0); bw = P["bw"]
    L, bob, head_dy, tilt = _angles(pose, t)
    if variant == "kakek": tilt += 0.05; head_dy += 8
    c.save(); c.push_group(); c.translate(x, y); c.scale(s * face, s)
    c.translate(0, bob)
    # legs first (hip at -175*legk)
    hipy = -175 * legk
    for (hx, a, k) in ((-24 * bw, L["lh"], L["lk"]), (24 * bw, L["rh"], L["rk"])):
        fx, fy = _limb(c, g, hx, hipy, a, 88 * legk, k, 86 * legk, 38 * bw, pants)
        c.save(); c.translate(fx + 10, fy + 6); c.scale(1.6, 1); c.new_path(); c.arc(0, 0, 17, math.pi, 2 * math.pi); c.close_path(); isi(c, g, shoe); c.restore()
    c.translate(0, -175 * (legk - 1))          # upper body sits on the hips
    c.save(); c.scale(1, bodyk)
    if variant == "rambut_panjang":
        c.save(); c.translate(0, (-412 + head_dy) / bodyk); rrect(c, -70, -30, 140, 210, 60); isi(c, g, hair); c.restore()
    sh_l, sh_r = (-64 * bw, -318), (64 * bw, -318)
    hl = _limb(c, g, *sh_l, -L["la"], 78, -L["le"], 72, 32, top_d)
    _circle(c, g, *hl, 15, skin)
    c.save(); c.scale(bw, 1)
    rad = 14 if P["kotak"] else 46
    if variant in ("rambut_panjang", "hijab"):
        c.new_path(); c.move_to(-70, -340); c.line_to(70, -340); c.line_to(96, -150); c.line_to(-96, -150); c.close_path(); isi(c, g, top)
    else:
        rrect(c, -78, -345, 156, 192, rad); isi(c, g, top)
    if variant == "hoodie":
        rrect(c, -46, -232, 92, 52, 18); isi(c, g, top_d)
        c.set_source_rgb(*mix(top, (1, 1, 1), 0.7)); c.set_line_width(5); c.set_line_cap(1)
        for dx in (-14, 14): c.move_to(dx, -330); c.line_to(dx, -290); c.stroke()
        c.save(); c.translate(0, -342); c.scale(1.5, 0.55); c.new_path(); c.arc(0, 0, 42, 0, 2 * math.pi); isi(c, g, top_d); c.restore()
    elif variant == "kemeja":
        c.new_path(); c.move_to(-26, -345); c.line_to(0, -300); c.line_to(26, -345); c.close_path(); isi(c, g, mix(top, (0, 0, 0), 0.12))
        c.new_path(); c.move_to(-10, -305); c.line_to(10, -305); c.line_to(16, -200); c.line_to(0, -180); c.line_to(-16, -200); c.close_path(); isi(c, g, g.acc)
    elif variant == "kakek":
        c.set_source_rgb(*top_d)
        for yy in (-300, -260, -220): c.arc(0, yy, 6, 0, 2 * math.pi); c.fill()
    elif variant == "anak":
        c.new_path(); c.arc(0, -260, 30, 0, 2 * math.pi); isi(c, g, mix(top, (1, 1, 1), 0.5))
    c.restore(); c.restore()
    hy = -412 * bodyk + head_dy - (40 if variant == "anak" else 0) - 62 * (headk - 1)
    c.save(); c.translate(0, hy); c.rotate(tilt); c.scale(headk, headk)
    if variant == "hijab":
        c.new_path(); c.save(); c.scale(1.0, 1.1); c.arc(0, 6, 80, 0, 2 * math.pi); c.restore(); isi(c, g, g.acc2)
        c.new_path(); c.move_to(-70, 40); c.curve_to(-80, 120, 80, 120, 70, 40); c.close_path(); isi(c, g, g.acc2)
        c.save(); c.scale(0.92, 1.05); c.new_path(); c.arc(0, 8, 56, 0, 2 * math.pi); isi(c, g, skin); c.restore()
    else:
        c.set_source_rgb(*skin); c.rectangle(-16, 50, 32, 30 + 62 * (headk - 1) / headk); c.fill()
        _circle(c, g, -60, 4, 12, skin); _circle(c, g, 60, 4, 12, skin)
        if P["kotak"]: rrect(c, -62, -60, 124, 124, 26); isi(c, g, skin)
        else: _circle(c, g, 0, 0, 62, skin)
        c.set_source_rgb(*hair)
        if variant == "kakek":
            for sx in (-1, 1): c.new_path(); c.arc(sx * 54, -6, 18, 0, 2 * math.pi); c.fill()
            c.set_line_width(7); c.set_line_cap(1); c.move_to(-18, 30); c.curve_to(-8, 22, 8, 22, 18, 30); c.stroke()
        elif P["kotak"]:
            rrect(c, -66, -66, 132, 50, 20); c.fill(); c.rectangle(-66, -30, 16, 40); c.fill(); c.rectangle(50, -30, 16, 40); c.fill()
        else:
            c.new_path(); c.arc(0, 0, 66, math.pi + 0.05, 2 * math.pi - 0.05)
            if variant == "kemeja":
                c.curve_to(62, -16, 30, -30, -10, -24); c.curve_to(-40, -22, -60, -12, -66, -3)
            else:
                c.curve_to(60, 6, 52, -14, 36, -20); c.curve_to(26, -8, 10, -14, 2, -24)
                c.curve_to(-8, -12, -26, -12, -32, -26); c.curve_to(-46, -12, -60, 4, -66, -3)
            c.close_path(); c.fill()
            for sx in (-1, 1): c.rectangle(sx * 66 - (10 if sx > 0 else 0), -8, 10, 22 if variant != "rambut_panjang" else 70); c.fill()
            if variant == "rambut_panjang":
                c.new_path(); c.arc(30, -50, 14, 0, 2 * math.pi); c.set_source_rgb(*g.acc2); c.fill()
    _face(c, g, mood, hair if variant != "kakek" else (0.15, 0.1, 0.08), t, seed * 0.7)
    if variant == "kakek":
        c.set_source_rgb(0.15, 0.1, 0.08); c.set_line_width(4)
        for ex in (-21, 21): c.new_path(); c.arc(ex, 10, 17, 0, 2 * math.pi); c.stroke()
        c.move_to(-4, 10); c.line_to(4, 10); c.stroke()
    c.restore()
    c.save(); c.scale(1, bodyk)
    hr = _limb(c, g, *sh_r, L["ra"], 78, L["re"], 72, 32, top)
    _circle(c, g, *hr, 16, skin)
    if prop: PROP.get(prop, lambda *a: None)(c, g, hr[0], hr[1])
    c.restore()
    c.pop_group_to_source(); c.paint_with_alpha(alpha); c.restore()


def mascot(c, g, x, y, s=1.0, pose="idle", t=0.0, mood="happy", prop=None, variant="maskot_bulat", alpha=1.0, face=1, seed=0):
    L, bob, _, tilt = _angles(pose, t)
    body = g.acc2 if variant == "maskot_bulat" else (0.98, 0.78, 0.22)
    c.save(); c.push_group(); c.translate(x, y); c.scale(s * face, s); c.translate(0, bob)
    for (hx, a, k) in ((-40, L["lh"], L["lk"]), (40, L["rh"], L["rk"])):
        fx, fy = _limb(c, g, hx, -110, a, 55, k, 55, 22, mix(body, (0, 0, 0), 0.45))
        c.save(); c.translate(fx + 8, fy + 4); c.scale(1.5, 1); c.new_path(); c.arc(0, 0, 14, math.pi, 2 * math.pi); c.close_path(); isi(c, g, (0.95, 0.95, 0.95)); c.restore()
    hl = _limb(c, g, -118, -230, -L["la"] - 0.3, 60, -L["le"], 55, 20, mix(body, (0, 0, 0), 0.45))
    c.save(); c.translate(0, -230); c.rotate(tilt)
    if variant == "maskot_koin":
        c.new_path(); c.arc(0, 0, 128, 0, 2 * math.pi); isi(c, g, mix(body, (0.5, 0.3, 0), 0.3))
        c.new_path(); c.arc(0, 0, 108, 0, 2 * math.pi); isi(c, g, body)
        c.set_source_rgba(0.6, 0.4, 0.0, 0.35); c.select_font_face("DejaVu Sans", 0, 1); c.set_font_size(46); c.move_to(-34, -52); c.show_text("Rp")
    else:
        c.new_path(); c.save(); c.scale(1.0, 0.92); c.arc(0, 0, 130, 0, 2 * math.pi); c.restore(); isi(c, g, body)
        c.new_path(); c.save(); c.translate(-40, -50); c.scale(1.4, 0.8); c.arc(0, 0, 26, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(1, 1, 1, 0.25); c.fill()
    c.save(); c.translate(0, 10); c.scale(1.25, 1.25); _face(c, g, mood, (0.12, 0.09, 0.08), t, seed); c.restore()
    c.restore()
    hr = _limb(c, g, 118, -230, L["ra"] + 0.3, 60, L["re"], 55, 20, mix(body, (0, 0, 0), 0.45))
    _circle(c, g, *hl, 12, (0.95, 0.95, 0.95)); _circle(c, g, *hr, 12, (0.95, 0.95, 0.95))
    if prop: PROP.get(prop, lambda *a: None)(c, g, hr[0], hr[1])
    c.pop_group_to_source(); c.paint_with_alpha(alpha); c.restore()


def tokoh(c, g, variant, x, y, s=1.0, **kw):
    if variant == "tanpa": return
    if variant.startswith("maskot"):
        kw.pop("top", None); return mascot(c, g, x, y, s * 1.05, variant=variant, **kw)
    return person(c, g, x, y, s, variant=variant, **kw)


# ---------------------------------------------------------------- props (drawn at hand position)
def _phone(c, g, x, y):
    rrect(c, x - 26, y - 92, 52, 96, 10); isi(c, g, (0.12, 0.12, 0.14)); rrect(c, x - 20, y - 84, 40, 76, 6); c.set_source_rgb(*g.acc2); c.fill()
def _book(c, g, x, y):
    rrect(c, x - 60, y - 70, 120, 86, 8); isi(c, g, g.acc2); c.set_source_rgb(*mix(g.acc2, (1, 1, 1), 0.7)); c.rectangle(x - 4, y - 70, 8, 86); c.fill()
def _cup(c, g, x, y):
    c.new_path(); c.move_to(x - 30, y - 80); c.line_to(x + 30, y - 80); c.line_to(x + 24, y + 6); c.line_to(x - 24, y + 6); c.close_path(); isi(c, g, (0.95, 0.94, 0.9))
    rrect(c, x - 34, y - 92, 68, 16, 6); isi(c, g, (0.45, 0.3, 0.2)); c.set_source_rgb(0.45, 0.3, 0.2); c.rectangle(x - 26, y - 50, 52, 22); c.fill()
def _money(c, g, x, y):
    rrect(c, x - 70, y - 50, 140, 70, 8); isi(c, g, (0.45, 0.75, 0.5)); c.set_source_rgb(0.3, 0.55, 0.35); c.new_path(); c.arc(x, y - 15, 18, 0, 2 * math.pi); c.fill()
def _coin(c, g, x, y):
    c.new_path(); c.arc(x, y - 30, 34, 0, 2 * math.pi); isi(c, g, (0.98, 0.78, 0.22))
def _jar(c, g, x, y):
    c.set_source_rgba(0.8, 0.9, 1.0, 0.35); rrect(c, x - 42, y - 86, 84, 100, 16); c.fill()
    c.set_source_rgb(*g.ink); c.set_line_width(5); rrect(c, x - 42, y - 86, 84, 100, 16); c.stroke()
    c.set_source_rgb(0.95, 0.75, 0.2)
    for dx, dy in [(-16, 0), (12, -2), (-2, -14)]:
        c.save(); c.translate(x + dx, y + dy); c.scale(1, 0.45); c.arc(0, 0, 15, 0, 2 * math.pi); c.fill(); c.restore()
def _dumbbell(c, g, x, y):
    c.set_source_rgb(*g.ink); c.set_line_width(12); c.move_to(x - 40, y); c.line_to(x + 40, y); c.stroke()
    for dx in (-48, 38): rrect(c, x + dx, y - 26, 12, 52, 4); isi(c, g, (0.3, 0.3, 0.33))
def _calc(c, g, x, y):
    rrect(c, x - 46, y - 120, 92, 130, 14); isi(c, g, (0.92, 0.92, 0.9)); rrect(c, x - 34, y - 106, 68, 34, 6); c.set_source_rgb(0.15, 0.15, 0.17); c.fill()
    c.set_source_rgb(0.5, 0.5, 0.52)
    for i in range(3):
        for j in range(3): c.rectangle(x - 30 + i * 22, y - 60 + j * 20, 16, 13); c.fill()
def _bag(c, g, x, y):
    c.new_path(); c.move_to(x - 44, y - 70); c.line_to(x + 44, y - 70); c.line_to(x + 50, y + 30); c.line_to(x - 50, y + 30); c.close_path(); isi(c, g, g.acc2)
    c.set_source_rgb(*g.ink); c.set_line_width(5); c.new_path(); c.arc(x, y - 70, 24, math.pi, 2 * math.pi); c.stroke()
def _letter(c, g, x, y):
    rrect(c, x - 60, y - 70, 120, 80, 6); isi(c, g, (0.97, 0.96, 0.92))
    c.set_source_rgb(*g.acc); c.set_line_width(4); c.move_to(x - 60, y - 70); c.line_to(x, y - 30); c.line_to(x + 60, y - 70); c.stroke()

PROP = {"phone": _phone, "book": _book, "cup": _cup, "money": _money, "coin": _coin, "jar": _jar, "dumbbell": _dumbbell,
        "calc": _calc, "bag": _bag, "letter": _letter}


# ---------------------------------------------------------------- chickens (sketch-comedy cast)
WARNA_AYAM = {"putih": ((0.97, 0.96, 0.93), (0.85, 0.83, 0.78)), "coklat": ((0.74, 0.47, 0.25), (0.55, 0.33, 0.16)),
              "hitam": ((0.20, 0.20, 0.22), (0.10, 0.10, 0.12)), "kuning": ((1.0, 0.85, 0.30), (0.90, 0.68, 0.15)),
              "oranye": ((0.95, 0.55, 0.22), (0.78, 0.38, 0.12)), "abu": ((0.68, 0.68, 0.70), (0.50, 0.50, 0.53)),
              "belang": ((0.92, 0.88, 0.80), (0.45, 0.30, 0.18))}
AKSESORI = ["", "kacamata", "topi", "dasi", "pita", "peci", "handuk"]
MERAH = (0.88, 0.18, 0.15); PARUH = (1.0, 0.72, 0.15); KAKI = (0.98, 0.62, 0.15)


def ayam(c, g, x, y, s=1.0, pose="idle", t=0.0, mood="neutral", warna="putih", aksesori="", bicara=False, prop=None, alpha=1.0, face=1, seed=0):
    """Original chicken character. y = ground. Height ~ 430*s. bicara=True opens/closes the beak."""
    body, shade = WARNA_AYAM.get(warna, WARNA_AYAM["putih"])
    L, bob, head_dy, tilt = _angles(pose, t)
    if pose == "walk": bob = -abs(math.sin(t * 2 * math.pi * 1.7)) * 12; tilt = 0.06 * math.sin(t * 2 * math.pi * 1.7)
    chibi = g.k.get("proporsi") == "chibi"; hk = 1.25 if chibi else 1.0
    c.save(); c.push_group(); c.translate(x, y); c.scale(s * face, s); c.translate(0, bob)
    # legs
    for i, hx in enumerate((-36, 36)):
        sw = (L["lh"] if i == 0 else L["rh"]) * 0.6
        kx, ky = hx + math.sin(sw) * 70, -10
        c.set_source_rgb(*KAKI); c.set_line_width(12); c.set_line_cap(1)
        c.new_path(); c.move_to(hx, -110); c.line_to(kx, ky); c.stroke()
        for a in (-0.6, 0, 0.6): c.new_path(); c.move_to(kx, ky); c.line_to(kx + 30 * math.sin(a + 1.2), ky + 8 + 6 * math.cos(a)); c.set_line_width(9); c.stroke()
    # tail
    for i, a in enumerate((-0.9, -0.5, -0.1)):
        c.save(); c.translate(-95, -230); c.rotate(a - 0.4); c.scale(1, 0.42); c.new_path(); c.arc(-60, 0, 62, 0, 2 * math.pi); c.restore()
        isi(c, g, mix(shade, (0, 0, 0), 0.08 * i))
    # body (egg)
    c.save(); c.translate(0, -215); c.scale(1.0, 1.12); c.new_path(); c.arc(0, 0, 112, 0, 2 * math.pi); c.restore(); isi(c, g, body)
    if warna == "belang":
        c.set_source_rgba(*shade, 0.9)
        for (dx, dy, r) in ((-40, -230, 22), (30, -180, 18), (10, -270, 14), (-10, -150, 16)): c.new_path(); c.arc(dx, dy, r, 0, 2 * math.pi); c.fill()
    # wings (pose)
    for side in (-1, 1):
        a = (L["la"] if side < 0 else L["ra"]); e = (L["le"] if side < 0 else L["re"])
        ang = -side * (0.15 + 0.75 * max(-0.3, min(2.4, a + 0.5 * e)))
        c.save(); c.translate(side * 92, -250); c.rotate(ang); c.scale(0.42, 1)
        c.new_path(); c.arc(0, 55, 62, 0, 2 * math.pi); c.restore(); isi(c, g, shade)
    if aksesori == "dasi":
        c.new_path(); c.move_to(-14, -300); c.line_to(14, -300); c.line_to(22, -190); c.line_to(0, -165); c.line_to(-22, -190); c.close_path(); isi(c, g, g.acc)
    if aksesori == "handuk":
        c.save(); c.translate(0, -305); c.scale(1.6, 0.45); c.new_path(); c.arc(0, 0, 60, 0, 2 * math.pi); c.restore(); isi(c, g, g.acc2)
    # head
    c.save(); c.translate(18, -345 + head_dy); c.rotate(tilt); c.scale(hk, hk)
    for i, (dx, r) in enumerate(((-22, 20), (0, 26), (22, 20))):     # comb
        c.new_path(); c.arc(dx, -62 - (8 if i == 1 else 0), r, 0, 2 * math.pi); isi(c, g, MERAH)
    c.new_path(); c.arc(0, 0, 68, 0, 2 * math.pi); isi(c, g, body)
    # beak (opens while talking)
    op = 0.0
    if bicara: op = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 7.5)
    if mood == "shock": op = max(op, 0.8)
    c.new_path(); c.move_to(56, -4); c.line_to(104, 4 - 6 * op); c.line_to(56, 16); c.close_path(); isi(c, g, PARUH)
    c.new_path(); c.move_to(56, 16); c.line_to(96, 16 + 14 * op); c.line_to(56, 26 + 10 * op); c.close_path(); isi(c, g, mix(PARUH, (0.6, 0.3, 0), 0.25))
    c.new_path(); c.move_to(60, 26 + 8 * op); c.curve_to(76, 40 + 8 * op, 70, 70 + 8 * op, 56, 62 + 8 * op); c.curve_to(48, 50, 50, 34, 60, 26 + 8 * op); isi(c, g, MERAH)   # wattle
    # eye + brow by mood
    c.set_source_rgb(0.08, 0.07, 0.07)
    blink = (t + seed * 0.37) % 3.3 < 0.12
    if mood == "tired" or blink:
        c.set_line_width(5); c.set_line_cap(1); c.move_to(20, -10); c.line_to(42, -10); c.stroke()
    else:
        c.new_path(); c.arc(32, -12, 10 if mood == "shock" else 8, 0, 2 * math.pi); c.fill()
        c.set_source_rgb(1, 1, 1); c.new_path(); c.arc(35, -15, 3, 0, 2 * math.pi); c.fill(); c.set_source_rgb(0.08, 0.07, 0.07)
    c.set_line_width(5); c.set_line_cap(1)
    if mood == "angry": c.move_to(14, -40); c.line_to(46, -28); c.stroke()
    elif mood in ("sad", "confused"): c.move_to(16, -30); c.line_to(46, -40); c.stroke()
    if mood in ("happy", "neutral", "wink"):
        c.set_source_rgba(1, 0.45, 0.4, 0.35); c.new_path(); c.arc(30, 22, 11, 0, 2 * math.pi); c.fill()
    # accessories on head
    if aksesori == "kacamata":
        c.set_source_rgb(0.1, 0.1, 0.1); c.set_line_width(5); c.new_path(); c.arc(32, -12, 18, 0, 2 * math.pi); c.stroke()
        c.move_to(14, -14); c.line_to(-30, -20); c.stroke()
    elif aksesori == "topi":
        c.new_path(); c.arc(-4, -40, 58, math.pi, 2 * math.pi); c.close_path(); isi(c, g, g.acc)
        rrect(c, -4, -46, 100, 16, 8); isi(c, g, mix(g.acc, (0, 0, 0), 0.25))
    elif aksesori == "peci":
        rrect(c, -50, -104, 96, 50, 10); isi(c, g, (0.1, 0.1, 0.12))
    elif aksesori == "pita":
        for sx in (-1, 1):
            c.new_path(); c.move_to(-20, -64); c.line_to(-20 + sx * 38, -88); c.line_to(-20 + sx * 38, -40); c.close_path(); isi(c, g, (0.95, 0.4, 0.6))
    c.restore()
    if prop:  # held under the right wing
        PROP.get(prop, lambda *a: None)(c, g, 110, -180)
    c.pop_group_to_source(); c.paint_with_alpha(alpha); c.restore()
