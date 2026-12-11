"""Word timing: match the script (what is shown) to the audio (what is said).

Sources, best first:
1. ElevenLabs/fal TTS timestamps (exact).
2. faster-whisper word timestamps on any uploaded voice (4-core VPS: ~15-30 s per minute of audio with 'small').
3. Pauses in the audio (silencedetect) + syllable spread: used when nothing else is available.

Output: list of {"w": display word, "s": start, "e": end, "line": line index}"""
import difflib, os, re, subprocess, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(s): return re.sub(r"[^0-9a-z]", "", s.lower())


def suku(s):
    s = s.lower()
    n = len(re.findall(r"[aiueo]+", s)) + 2 * len(re.findall(r"\d", s))
    return max(1, n)


def durasi(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def ke_wav(src, dst, sr=44100):
    """Any audio/video format -> mono wav (ffmpeg reads mp3, m4a, ogg/opus voice notes, 3gp, amr, wav, flac, aac, mp4, webm...)."""
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", str(sr), dst], check=True)
    return dst


# ---------------------------------------------------------------- sources
def dari_karakter(al):
    """ElevenLabs character alignment -> spoken words."""
    if not al: return []
    chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    out, cur, s0, e0 = [], "", None, None
    for ch, a, b in zip(chars, st, en):
        if ch.isspace():
            if cur: out.append({"w": cur, "s": s0, "e": e0}); cur = ""
            continue
        if not cur: s0 = a
        cur += ch; e0 = b
    if cur: out.append({"w": cur, "s": s0, "e": e0})
    return [w for w in out if not (w["w"].startswith("[") and w["w"].endswith("]"))]


_model = None


def whisper(path, lang="id"):
    """faster-whisper word timestamps. Returns [] if not installed."""
    global _model
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return []
    try:
        if _model is None:
            size = os.getenv("WHISPER_MODEL", "small")
            _model = WhisperModel(size, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4,
                                  download_root=os.path.join(ROOT, "models", "whisper"))
        segs, _ = _model.transcribe(path, language=lang, word_timestamps=True, vad_filter=True, beam_size=1)
        out = []
        for s in segs:
            for w in (s.words or []):
                t = w.word.strip()
                if t: out.append({"w": t, "s": float(w.start), "e": float(w.end)})
        return out
    except Exception as e:
        print("whisper tidak tersedia:", str(e)[:200]); return []


def jeda(path, db=-35, d=0.25):
    """speech segments [(start, end)] from silence detection."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", f"silencedetect=noise={db}dB:d={d}", "-f", "null", "-"], capture_output=True, text=True)
    sil = [(float(a), float(b)) for a, b in zip(re.findall(r"silence_start: ([\d.]+)", r.stderr), re.findall(r"silence_end: ([\d.]+)", r.stderr))]
    D = durasi(path); segs = []; cur = 0.0
    for a, b in sil:
        if a - cur > 0.08: segs.append((cur, a))
        cur = b
    if D - cur > 0.08: segs.append((cur, D))
    return segs


# ---------------------------------------------------------------- matching
def _spread(tokens, s, e):
    w = [suku(t) for t in tokens]; tot = sum(w) or 1; x = s; out = []
    for t, k in zip(tokens, w):
        d = (e - s) * k / tot; out.append((x, x + d)); x += d
    return out


def cocokkan(lines, spoken):
    """lines: display text per line. spoken: [{'w','s','e'}] in order. -> timed display words."""
    disp = [(li, tok) for li, ln in enumerate(lines) for tok in ln.split()]
    if not disp: return []
    if not spoken: raise ValueError("tidak ada kata terucap")
    a = [norm(t) for _, t in disp]; b = [norm(w["w"]) for w in spoken]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    times = [None] * len(disp)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1): times[i1 + k] = (spoken[j1 + k]["s"], spoken[j1 + k]["e"])
        elif tag == "replace":  # e.g. '37' vs 'tiga puluh tujuh': spread the spoken span over the display tokens
            s, e = spoken[j1]["s"], spoken[j2 - 1]["e"]
            for k, se in enumerate(_spread([t for _, t in disp[i1:i2]], s, e)): times[i1 + k] = se
    # fill gaps (display words never spoken) between neighbours
    i = 0
    while i < len(times):
        if times[i] is None:
            j = i
            while j < len(times) and times[j] is None: j += 1
            s = times[i - 1][1] if i > 0 else (spoken[0]["s"])
            e = times[j][0] if j < len(times) else spoken[-1]["e"]
            if e <= s: e = s + 0.2 * (j - i)
            for k, se in enumerate(_spread([t for _, t in disp[i:j]], s, e)): times[i + k] = se
            i = j
        else: i += 1
    out = []
    for (li, tok), (s, e) in zip(disp, times):
        out.append({"w": tok, "s": round(s, 3), "e": round(max(e, s + 0.05), 3), "line": li})
    for k in range(1, len(out)):  # monotonic
        if out[k]["s"] < out[k - 1]["s"]: out[k]["s"] = out[k - 1]["s"]
    return out


def _kelompok(L, segs):
    """DP: split speech segments into len(L) consecutive groups whose speaking time matches each line's syllables,
    preferring to cut at long pauses."""
    n, m = len(segs), len(L)
    if n < m:  # fewer segments than lines: split the longest segments
        segs = list(segs)
        while len(segs) < m:
            k = max(range(len(segs)), key=lambda i: segs[i][1] - segs[i][0]); a, b = segs[k]; mid = (a + b) / 2
            segs[k:k + 1] = [(a, mid), (mid, b)]
        n = len(segs)
    rate = sum(b - a for a, b in segs) / max(1, sum(L))
    gap = [segs[i + 1][0] - segs[i][1] if i + 1 < n else 1.0 for i in range(n)]
    INF = float("inf"); best = [[INF] * (n + 1) for _ in range(m + 1)]; back = [[0] * (n + 1) for _ in range(m + 1)]
    best[0][0] = 0.0
    for l in range(1, m + 1):
        for j in range(l, n - (m - l) + 1):
            for i in range(l - 1, j):
                if best[l - 1][i] == INF: continue
                d = segs[j - 1][1] - segs[i][0]; exp = L[l - 1] * rate
                cost = best[l - 1][i] + ((d - exp) / max(exp, 0.4)) ** 2 - 0.8 * min(gap[j - 1], 1.0)
                if cost < best[l][j]: best[l][j] = cost; back[l][j] = i
    groups = []; j = n
    for l in range(m, 0, -1):
        i = back[l][j]; groups.append(segs[i:j]); j = i
    return groups[::-1]


def dari_jeda(lines, segs):
    """Fallback: give each line a run of speech segments in proportion to its length, then spread words by syllables."""
    if not segs: raise ValueError("audio kosong")
    L = [sum(suku(t) for t in ln.split()) for ln in lines]
    groups = _kelompok(L, segs)
    out = []
    for li, (ln, g) in enumerate(zip(lines, groups)):
        toks = ln.split(); s, e = g[0][0], g[-1][1]
        for tok, (a, b) in zip(toks, _spread(toks, s, e)):
            out.append({"w": tok, "s": round(a, 3), "e": round(b, 3), "line": li})
    return out


def kalimat_dari_kata(words, max_words=16):
    """group whisper words into sentences/lines."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w["w"]); end = i == len(words) - 1
        gap = 9 if end else words[i + 1]["s"] - w["e"]
        if end or re.search(r"[.?!]$", w["w"]) or gap > 0.6 or (len(cur) >= max_words and gap > 0.2):
            out.append(" ".join(cur)); cur = []
    return out


def waktu_audio(lines, audio_path, spoken=None):
    """Best available timing for an existing audio file + its script lines."""
    spoken = spoken or whisper(audio_path)
    if spoken:
        try: return cocokkan(lines, spoken), "whisper"
        except Exception as e: print("cocokkan gagal:", e)
    return dari_jeda(lines, jeda(audio_path)), "jeda"
