"""Final audio: voice + optional background music (ducked under the voice) + light sound effects
(pop on badges, tick on list items, whoosh on scene changes, tap when a drawing lands, ding on a number, rising sweep under charts,
boom on a surprise), synthesised here — no sound files needed."""
import json, os, random, subprocess, wave
import numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIK = os.path.join(ROOT, "data", "musik")


def _pop(r):
    n = int(0.09 * SR); t = np.arange(n) / SR
    f = 520 + 520 * t / t[-1]; ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 38) * 0.35


def _tik(r):
    n = int(0.03 * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 160) * 0.25


def _wus(r):
    n = int(0.32 * SR); rng = np.random.default_rng(r)
    x = rng.standard_normal(n); x = np.convolve(x, np.ones(18) / 18, mode="same")
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return x * env * 0.22


def _ding(r):   # number / answer reveal: small bell
    n = int(0.6 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1320 * t) + 0.45 * np.sin(2 * np.pi * 2640 * t) + 0.2 * np.sin(2 * np.pi * 3960 * t)) * np.exp(-t * 7) * 0.16


def _naik(r):   # rising sweep under a chart/counter
    n = int(0.55 * SR); t = np.arange(n) / SR
    f = 260 + 900 * (t / t[-1]) ** 2; ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.sin(np.linspace(0, np.pi, n)) ** 1.5 * 0.14


def _tap(r):    # soft thump when a drawing lands
    n = int(0.14 * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * 150 * t * (1 - 0.5 * t / t[-1])) * np.exp(-t * 30) * 0.42


def _kejut(r):  # low boom + air for a surprising fact
    n = int(0.7 * SR); t = np.arange(n) / SR; rng = np.random.default_rng(r)
    boom = np.sin(2 * np.pi * 55 * t) * np.exp(-t * 5) * 0.5
    air = np.convolve(rng.standard_normal(n), np.ones(40) / 40, mode="same") * np.exp(-t * 6) * 0.25
    return boom + air


SYN = {"pop": _pop, "tik": _tik, "wus": _wus, "ding": _ding, "naik": _naik, "tap": _tap, "kejut": _kejut}


def sfx_track(events, dur, out):
    buf = np.zeros(int((dur + 1) * SR), dtype=np.float32)
    for i, (t, kind) in enumerate(events):
        if kind not in SYN or t < 0: continue
        s = SYN[kind](i); a = int(t * SR); b = min(len(buf), a + len(s)); buf[a:b] += s[: b - a].astype(np.float32)
    pcm = (np.clip(buf, -1, 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out


def pilih_musik(state_store=None, hindari=None):
    if not os.path.isdir(MUSIK): return None
    fs = [os.path.join(MUSIK, f) for f in os.listdir(MUSIK) if f.lower().endswith((".mp3", ".m4a", ".ogg", ".wav", ".aac", ".flac"))]
    fs = [f for f in fs if os.path.basename(f) not in (hindari or [])] or fs
    return random.choice(fs) if fs else None


def gabung(video, voice, out, events, dur, musik=None, sfx=True, vol_musik=0.16):
    job = os.path.dirname(out)
    inputs = ["-i", video, "-i", voice]; fl = []; idx = 2
    fl.append("[1:a]aresample=44100,aformat=channel_layouts=stereo,apad[v0]")
    vlab = "[v0]"; mix = [vlab]
    if sfx and events:
        sp = sfx_track(events, dur, os.path.join(job, "sfx.wav")); inputs += ["-i", sp]
        fl.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.9[s]"); mix.append("[s]"); idx += 1
    if musik:
        inputs += ["-stream_loop", "-1", "-i", musik]
        fl.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume={vol_musik},afade=t=out:st={max(0, dur - 1.5):.2f}:d=1.5[m0]")
        fl.append("[v0]asplit=2[v][vk]"); mix[0] = "[v]"
        fl.append("[m0][vk]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[m]")
        mix.append("[m]"); idx += 1
    fl.append("".join(mix) + f"amix=inputs={len(mix)}:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]")
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(fl), "-map", "0:v", "-map", "[a]",
                                                      "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    return out


def kecilkan(src, dst, max_mb=48):
    """Telegram bots can send at most 50 MB."""
    if os.path.getsize(src) <= max_mb * 1024 * 1024: return src
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "libx264", "-crf", "27", "-preset", "veryfast", "-vf", "scale=720:-2",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst], check=True)
    return dst
