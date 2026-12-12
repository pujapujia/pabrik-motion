"""Sinkronisasi Arsip Sinematik: waktu kata → teks layar, batas adegan, dan pas durasi akun."""
import difflib, os, re, subprocess
from .. import selaras as S


def norm(s): return re.sub(r"[^0-9a-z]", "", str(s).lower())


def cocokkan(adegan, words):
    """Kata naskah ↔ kata yang terdengar (suara rekaman sendiri). Mengisi adegan['_t']."""
    naskah = [(i, w) for i, a in enumerate(adegan) for w in a["narasi"].split()]
    A = [norm(w) for _, w in naskah]; B = [norm(w["w"]) for w in words]
    peta = {}
    for blk in difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks():
        for k in range(blk.size): peta[blk.a + k] = blk.b + k
    out = []
    for j, (ai, w) in enumerate(naskah):
        if j in peta: s, e = words[peta[j]]["s"], words[peta[j]]["e"]
        else:
            kiri = max([k for k in peta if k < j], default=None); kanan = min([k for k in peta if k > j], default=None)
            s0 = words[peta[kiri]]["e"] if kiri is not None else 0.0
            s1 = words[peta[kanan]]["s"] if kanan is not None else (words[-1]["e"] if words else s0 + 0.4)
            n = (kanan - kiri - 1) if (kiri is not None and kanan is not None) else 1
            pos = (j - kiri) if kiri is not None else 1
            s = s0 + (s1 - s0) * (pos - 1) / max(1, n); e = s0 + (s1 - s0) * pos / max(1, n)
        out.append({"w": w, "s": round(s, 3), "e": round(e, 3), "adegan": ai})
    for i, a in enumerate(adegan):
        ks = [k for k in out if k["adegan"] == i]
        a["_t"] = (ks[0]["s"], ks[-1]["e"]) if ks else (0, 0)
    return out


def pas_durasi(wav, kata, adegan, folder, target):
    """Tempo narasi diubah sedikit (0,90–1,15×) supaya pas ±target detik. Waktu kata & adegan ikut diskalakan."""
    d = S.durasi(wav); faktor = 1.0
    if d > target - 0.8: faktor = min(1.15, d / (target - 0.9))
    elif d < target - 5: faktor = max(0.9, d / (target - 2.5))
    if abs(faktor - 1) > 0.01:
        out = os.path.join(folder, "suara_tempo.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-filter:a", f"atempo={faktor:.4f}", out], check=True)
        os.replace(out, wav)
        for k in kata: k["s"] = round(k["s"] / faktor, 3); k["e"] = round(k["e"] / faktor, 3)
        for a in adegan: a["_t"] = (round(a["_t"][0] / faktor, 3), round(a["_t"][1] / faktor, 3))
    d = S.durasi(wav)
    return max(float(target), round(d + 1.0, 2)), faktor


def teks_layar(kata, adegan):
    kunci = {i: {norm(x) for k in a.get("kata_kunci", []) for x in str(k).split()} for i, a in enumerate(adegan)}
    return [{"t": k["w"], "s": k["s"], "e": k["e"], "a": bool(norm(k["w"])) and norm(k["w"]) in kunci.get(k["adegan"], set())} for k in kata]


def waktu_adegan(adegan, total):
    for i, a in enumerate(adegan):
        a["mulai"] = 0.0 if i == 0 else round(a["_t"][0] - 0.12, 3)
        a["selesai"] = round(adegan[i + 1]["_t"][0] - 0.12, 3) if i + 1 < len(adegan) else total
