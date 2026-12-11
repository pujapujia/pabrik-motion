"""Narration. Each account locks ONE voice + its settings, so the narrator sounds the same in every video.
The whole script is spoken in one TTS call (consistent intonation) and returns word timestamps."""
import base64, os, subprocess
import requests
from .keys import KeyPool, cek_error
from . import selaras

EL = "https://api.elevenlabs.io"
FAL = "https://fal.run"
FAL_TTS = ["fal-ai/elevenlabs/tts/multilingual-v2", "fal-ai/elevenlabs/tts/eleven-v3"]
FAL_VOICES = ["Brian", "George", "Daniel", "Bill", "Callum", "Liam", "Will", "Eric", "Chris", "Roger", "Charlie", "River",
              "Rachel", "Aria", "Sarah", "Laura", "Charlotte", "Alice", "Matilda", "Jessica", "Lily"]
MODELS = ["eleven_multilingual_v2", "eleven_v3", "eleven_flash_v2_5"]
DEFAULT_SETTINGS = {"model": "eleven_multilingual_v2", "stability": 0.5, "similarity": 0.8, "style": 0.25, "speed": 1.0}
PRESET = {  # narrator settings presets (all stay fixed once chosen)
    "stabil": {"stability": 0.65, "style": 0.1, "speed": 1.0},
    "ekspresif": {"stability": 0.35, "style": 0.5, "speed": 1.03},
    "santai": {"stability": 0.5, "style": 0.3, "speed": 1.05},
    "tenang": {"stability": 0.7, "style": 0.15, "speed": 0.95},
    "semangat": {"stability": 0.35, "style": 0.6, "speed": 1.08},
}


def el_voices(key):
    r = requests.get(EL + "/v2/voices?page_size=100", headers={"xi-api-key": key}, timeout=30)
    if r.status_code != 200: cek_error(r, "ElevenLabs")
    out = []
    for v in r.json().get("voices", []):
        lab = v.get("labels") or {}
        out.append({"id": v["voice_id"], "name": v.get("name", "?"), "gender": lab.get("gender", ""), "age": lab.get("age", ""),
                    "desc": " ".join(str(x) for x in (lab.get("accent", ""), lab.get("description", ""), lab.get("use_case", "")) if x)})
    return out


def daftar_suara(store, provider):
    if provider == "fal": return [{"id": n, "name": n, "gender": "", "age": "", "desc": ""} for n in FAL_VOICES]
    return KeyPool(store, "elevenlabs").call(el_voices)


def _el_tts(key, voice_id, text, st):
    model = st.get("model", DEFAULT_SETTINGS["model"])
    vs = {"stability": st.get("stability", 0.5), "similarity_boost": st.get("similarity", 0.8)}
    if model != "eleven_v3":
        vs.update(style=st.get("style", 0.25), speed=st.get("speed", 1.0), use_speaker_boost=True)
    else:
        vs["stability"] = min([0.0, 0.5, 1.0], key=lambda x: abs(x - vs["stability"]))
    body = {"text": text, "model_id": model, "voice_settings": vs}
    if model != "eleven_multilingual_v2": body["language_code"] = "id"
    url = f"{EL}/v1/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128"
    r = requests.post(url, headers={"xi-api-key": key, "Content-Type": "application/json"}, json=body, timeout=300)
    if r.status_code == 422 and "language_code" in r.text:
        body.pop("language_code", None); r = requests.post(url, headers={"xi-api-key": key, "Content-Type": "application/json"}, json=body, timeout=300)
    if r.status_code != 200: cek_error(r, "ElevenLabs")
    js = r.json()
    return base64.b64decode(js["audio_base64"]), selaras.dari_karakter(js.get("alignment") or js.get("normalized_alignment"))


def _fal_tts(key, voice, text, st):
    last = None
    for model in FAL_TTS:
        body = {"text": text, "voice": voice or "Brian", "stability": st.get("stability", 0.5), "similarity_boost": st.get("similarity", 0.8),
                "style": st.get("style", 0.25), "speed": st.get("speed", 1.0), "timestamps": True, "language_code": "id"}
        h = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
        r = requests.post(f"{FAL}/{model}", headers=h, json=body, timeout=300)
        if r.status_code == 404: last = r.text; continue
        if r.status_code == 422:
            for k in ("language_code", "speed", "style"): body.pop(k, None)
            r = requests.post(f"{FAL}/{model}", headers=h, json=body, timeout=300)
        if r.status_code != 200: cek_error(r, "fal")
        js = r.json(); audio = requests.get(js["audio"]["url"], timeout=120).content
        words = []
        for x in js.get("timestamps") or []:
            if isinstance(x, dict) and (x.get("word") or x.get("text")):
                words.append({"w": x.get("word") or x.get("text"), "s": float(x.get("start", x.get("start_time", 0))), "e": float(x.get("end", x.get("end_time", 0)))})
        return audio, words
    raise RuntimeError(f"fal: tidak ada model TTS yang tersedia ({last})")


def bicara(store, narator, text, out_mp3):
    """narator = {'provider','voice_id','voice_name','settings'} (locked per account). Returns spoken words with times."""
    prov = narator.get("provider", "elevenlabs"); st = dict(DEFAULT_SETTINGS, **(narator.get("settings") or {}))
    pool = KeyPool(store, prov)
    if prov == "fal": audio, words = pool.call(lambda k: _fal_tts(k, narator.get("voice_id"), text, st))
    else: audio, words = pool.call(lambda k: _el_tts(k, narator["voice_id"], text, st))
    open(out_mp3, "wb").write(audio)
    return words


def contoh(store, narator, out_mp3, kalimat="Halo! Ini contoh suara narator untuk akun ini. Kedengarannya pas, nggak?"):
    bicara(store, narator, kalimat, out_mp3); return out_mp3


def scribe(store, path):
    """Speech-to-text with word times through ElevenLabs Scribe (when Whisper is not available)."""
    def f(k):
        with open(path, "rb") as fh:
            r = requests.post(EL + "/v1/speech-to-text", headers={"xi-api-key": k},
                              data={"model_id": "scribe_v1", "language_code": "ind", "timestamps_granularity": "word"},
                              files={"file": (os.path.basename(path), fh)}, timeout=600)
        if r.status_code != 200: cek_error(r, "ElevenLabs")
        return r.json()
    try:
        js = KeyPool(store, "elevenlabs").call(f)
    except Exception as e:
        print("scribe:", e); return []
    return [{"w": w["text"].strip(), "s": w["start"], "e": w["end"]} for w in js.get("words", []) if w.get("type", "word") == "word" and w["text"].strip()]


def kata_audio(store, wav):
    """word times for an uploaded voice: Whisper on the VPS first, ElevenLabs Scribe second."""
    try:
        w = selaras.whisper(wav)
        if w: return w, "whisper"
    except Exception as e:
        print("whisper:", e)
    w = scribe(store, wav)
    return w, ("scribe" if w else "none")


def bicara_dialog(store, lines, pemeran, narator, out_wav, jeda=0.28):
    """Sketch dialogue: every line is spoken by its character's own locked voice, then joined with short gaps.
    lines: [{'speaker','ucap'}]; pemeran: id -> {'voice': narator-like dict}; returns spoken words with times on the joined track."""
    tmpdir = os.path.dirname(out_wav); parts = []; words = []; t = 0.0
    for i, ln in enumerate(lines):
        pm = pemeran.get(ln.get("speaker")) or {}
        nar = pm.get("voice") or narator
        if not nar: raise RuntimeError(f"Pemeran '{ln.get('speaker')}' belum punya suara.")
        mp3 = os.path.join(tmpdir, f"baris_{i:02d}.mp3"); ws = bicara(store, nar, ln["ucap"], mp3)
        wav = mp3[:-4] + ".wav"; selaras.ke_wav(mp3, wav); d = selaras.durasi(wav)
        if not ws: ws = [{"w": w, "s": a, "e": b} for w, (a, b) in zip(ln["ucap"].split(), selaras._spread(ln["ucap"].split(), 0.05, d - 0.05))]
        words += [{"w": w["w"], "s": round(w["s"] + t, 3), "e": round(w["e"] + t, 3)} for w in ws]
        parts.append(wav); t += d
        g = float(ln.get("jeda", jeda))
        if i + 1 < len(lines) and g > 0:
            sil = os.path.join(tmpdir, f"jeda_{i:02d}.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{g:.2f}", sil], check=True)
            parts.append(sil); t += g
    lst = os.path.join(tmpdir, "dialog.txt"); open(lst, "w").write("".join(f"file '{os.path.basename(p)}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "44100", "-ac", "1", out_wav], check=True, cwd=tmpdir)
    return words
