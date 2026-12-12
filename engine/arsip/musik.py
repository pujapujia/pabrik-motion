"""Musik latar disintesis sendiri (bebas hak cipta), mengikuti suasana video."""
import wave
import numpy as np

SR = 44100
SUASANA = {   # akar Hz, interval akor (semiton), tempo denyut (Hz), kecerahan
    "tegang": (41.2, [0, 12, 15, 19, 24], 1.0, 0.25),
    "misteri": (43.65, [0, 12, 14, 18, 22], 0.6, 0.3),
    "haru": (49.0, [0, 12, 15, 19, 22, 27], 0.0, 0.35),
    "semangat": (55.0, [0, 12, 16, 19, 24, 28], 2.0, 0.5),
    "hangat": (55.0, [0, 12, 16, 19, 23], 0.0, 0.45),
    "megah": (41.2, [0, 7, 12, 19, 24, 28], 0.5, 0.4),
}


def buat(suasana, detik, keluar, seed=1):
    akar, iv, denyut, terang = SUASANA.get(suasana, SUASANA["misteri"])
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR * detik)) / SR
    pad = np.zeros_like(t)
    for i, s in enumerate(iv):
        f = akar * 2 ** (s / 12); a = 0.32 / (1 + i * 0.7)
        pad += a * np.sin(2 * np.pi * f * t + 0.5 * np.sin(2 * np.pi * (0.04 + 0.01 * i) * t))
        if terang > 0.3: pad += a * 0.25 * np.sin(2 * np.pi * f * 2 * t)
    if denyut:
        env = 0.55 + 0.45 * (np.sin(2 * np.pi * denyut * t) * 0.5 + 0.5) ** 6
        pad *= env
    # melodi lembut: nada-nada dari akor, satu tiap 3,2 detik
    mel = np.zeros_like(t); notes = [akar * 4 * 2 ** (iv[k % len(iv)] / 12) for k in rng.permutation(len(iv) * 3)]
    for k, f in enumerate(notes):
        st = 1.5 + k * 3.2
        if st > detik: break
        seg = (t >= st) & (t < st + 3.4); tt = t[seg] - st
        mel[seg] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 1.1) * 0.07 * (0.6 + terang)
    udara = np.convolve(rng.normal(0, 1, len(t)), np.ones(500) / 500, "same") * 0.05
    x = (pad * 0.6 + mel + udara) * np.minimum(1, t / 2.0) * np.minimum(1, (detik - t) / 3.0)
    x = x / (np.abs(x).max() + 1e-6) * 0.8
    pcm = (x * 32767).astype(np.int16)
    with wave.open(keluar, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.stack([pcm, pcm], 1).tobytes())
    return keluar
