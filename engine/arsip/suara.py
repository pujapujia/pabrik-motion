"""Narator Arsip Sinematik: suara akun yang terkunci, tapi tiap adegan dibacakan dengan emosinya sendiri
(eleven_v3: audio tag; model lain: gaya/kecepatan disesuaikan). Batas waktu tiap adegan jadi pasti → sinkron."""
import os, subprocess
from .. import suara as V, selaras as S
from ..keys import KeyPool

JEDA = 0.18
EMOSI = {  # (stability, style, faktor kecepatan) untuk model non-v3
    "curious": (0.42, 0.45, 1.0), "excited": (0.3, 0.65, 1.05), "whispers": (0.62, 0.2, 0.95), "serious": (0.6, 0.25, 0.98),
    "sad": (0.55, 0.35, 0.94), "surprised": (0.3, 0.6, 1.04), "dramatic": (0.35, 0.55, 0.97), "calm": (0.7, 0.12, 0.98),
    "mischievously": (0.35, 0.5, 1.03), "sighs": (0.5, 0.3, 0.96),
}


def _sunyi(path, detik):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{detik:.2f}", path], check=True)
    return path


def bicara(store, narator, adegan, folder, progress=None):
    """Mengisi adegan[i]['_t'] = (mulai, selesai). Mengembalikan (wav, kata[{w,s,e,adegan}])."""
    prov = narator.get("provider", "elevenlabs")
    dasar = dict(V.DEFAULT_SETTINGS, **(narator.get("settings") or {}))
    pool = KeyPool(store, prov)
    bagian, kata, t = [], [], 0.0
    for i, a in enumerate(adegan):
        if progress: progress(f"🎙️ Narator adegan {i + 1}/{len(adegan)} ({a.get('emosi') or 'netral'})")
        teks = a["narasi"].strip(); emo = a.get("emosi") or ""
        st = dict(dasar)
        if prov != "fal" and st.get("model") == "eleven_v3":
            ucap = (f"[{emo}] " if emo else "") + teks
        else:
            ucap = teks
        if emo in EMOSI and (prov == "fal" or st.get("model") != "eleven_v3"):
            stab, sty, spd = EMOSI[emo]
            st["stability"] = round((st.get("stability", 0.5) + stab) / 2, 2)
            st["style"] = round((st.get("style", 0.25) + sty) / 2, 2)
            st["speed"] = round(max(0.85, min(1.15, st.get("speed", 1.0) * spd)), 2)
        mp3 = os.path.join(folder, f"arsip_suara_{i:02d}.mp3")
        if prov == "fal": audio, words = pool.call(lambda k: V._fal_tts(k, narator.get("voice_id"), ucap, st))
        else: audio, words = pool.call(lambda k: V._el_tts(k, narator["voice_id"], ucap, st))
        open(mp3, "wb").write(audio)
        wav = S.ke_wav(mp3, mp3[:-4] + ".wav") or mp3[:-4] + ".wav"
        d = S.durasi(wav)
        words = [w for w in (words or []) if not (str(w["w"]).startswith("[") or str(w["w"]).endswith("]"))]
        if not words: words = _sebar(teks.split(), 0.05, d - 0.05)
        a["_t"] = (round(t, 3), round(t + d, 3))
        kata += [{"w": w["w"], "s": round(w["s"] + t, 3), "e": round(w["e"] + t, 3), "adegan": i} for w in words]
        bagian.append(wav); t += d
        if i + 1 < len(adegan):
            bagian.append(_sunyi(os.path.join(folder, f"arsip_jeda_{i:02d}.wav"), JEDA)); t += JEDA
    lst = os.path.join(folder, "arsip_narasi.txt")
    open(lst, "w").write("".join(f"file '{os.path.basename(p)}'\n" for p in bagian))
    out = os.path.join(folder, "suara.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "44100", "-ac", "1", out], check=True, cwd=folder)
    for p in bagian + [lst]:
        try: os.remove(p)
        except Exception: pass
    for f in os.listdir(folder):
        if f.startswith("arsip_suara_") and f.endswith(".mp3"): os.remove(os.path.join(folder, f))
    return out, kata


def _sebar(kata, a, b):
    suku = [max(1, sum(1 for ch in w.lower() if ch in "aiueo")) for w in kata]; tot = sum(suku) or 1; t = a; out = []
    for w, n in zip(kata, suku):
        d = (b - a) * n / tot; out.append({"w": w, "s": round(t, 3), "e": round(t + d * 0.92, 3)}); t += d
    return out
