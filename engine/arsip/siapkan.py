"""Menyiapkan aset bawaan yang tidak disimpan di git: font (dari npm @fontsource), efek suara & tekstur
(disintesis, bebas hak cipta), untuk mesin Remotion gaya Arsip Sinematik. Aman dijalankan berulang.
Pemakaian: python -m engine.arsip.siapkan"""
import os, shutil, sys, wave
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PUB = os.path.join(ROOT, "remotion", "public"); os.makedirs(PUB, exist_ok=True)
NM = os.path.join(ROOT, "remotion", "node_modules", "@fontsource")
SR = 48000; rng = np.random.default_rng(11)

FONT = {"montserrat-latin-800-normal.woff2": "montserrat", "inter-latin-700-normal.woff2": "inter",
        "special-elite-latin-400-normal.woff2": "special-elite", "permanent-marker-latin-400-normal.woff2": "permanent-marker"}
for f, pkg in FONT.items():
    src = os.path.join(NM, pkg, "files", f)
    if not os.path.exists(src): sys.exit(f"font {f} tidak ada — jalankan `npm install` di remotion/ dulu")
    shutil.copy(src, os.path.join(PUB, f))


def tulis(nama, x):
    x = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(os.path.join(PUB, nama), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.stack([x, x], 1).tobytes())


def lowpass_sweep(n, f):
    nz = rng.normal(0, 1, n); out = np.zeros(n); lp = 0.0
    a = np.minimum(1, 2 * np.pi * f / SR)
    for i in range(n): lp += a[i] * (nz[i] - lp); out[i] = lp
    return out

n = int(SR * 0.7); t = np.arange(n) / SR
tulis("whoosh.wav", lowpass_sweep(n, 400 + 3000 * np.sin(np.pi * t / t[-1]) ** 2) * np.sin(np.pi * t / t[-1]) ** 2 * 0.8)
n = int(SR * 0.15); t = np.arange(n) / SR; tulis("pop.wav", np.sin(2 * np.pi * (700 - 1800 * t) * t) * np.exp(-t * 30) * 0.5)
n = int(SR * 0.04); t = np.arange(n) / SR; tulis("tik.wav", np.sin(2 * np.pi * 3000 * t) * np.exp(-t * 150) * 0.4)
n = int(SR * 0.06); t = np.arange(n) / SR
tulis("ketik.wav", rng.normal(0, 1, n) * np.exp(-t * 120) * 0.5 + np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 200) * 0.3)
n = int(SR * 3); t = np.arange(n) / SR
boom = np.sin(2 * np.pi * (55 * np.exp(-t * 1.2) + 20) * t) * np.exp(-t * 1.3)
rum = np.convolve(rng.normal(0, 1, n), np.ones(200) / 200, "same") * np.exp(-t * 1.0) * 3
tulis("tabrak.wav", (boom * 0.9 + rum * 0.5 + rng.normal(0, 1, n) * np.exp(-((t - 0.25) / 0.35) ** 2) * 0.25) * 0.8)
n = int(SR * 0.5); t = np.arange(n) / SR
tulis("spidol.wav", np.convolve(rng.normal(0, 1, n), np.ones(8) / 8, "same") * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t)) * np.sin(np.pi * t / t[-1]) * 0.18)

# tekstur meja gelap + butiran film
H, W = 1920, 1080
nz = cv2.resize(rng.normal(0, 1, (240, 135)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
fn = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.2)
serat = cv2.resize(cv2.GaussianBlur(rng.normal(0, 1, (H, 60)).astype(np.float32), (0, 0), 3), (W, H))
meja = np.array([22, 30, 40], np.float32) + nz[..., None] * 6 + fn[..., None] * 4 + serat[..., None] * 5
yy, xx = np.mgrid[0:H, 0:W]; lamp = np.exp(-(((xx - 540) / 700) ** 2 + ((yy - 760) / 900) ** 2))
meja = meja * (0.55 + 0.75 * lamp[..., None]) + np.array([10, 14, 22]) * lamp[..., None]
cv2.imwrite(os.path.join(PUB, "meja.jpg"), meja.clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])
g = rng.normal(128, 26, (1020, 600)).clip(0, 255).astype(np.uint8)
cv2.imwrite(os.path.join(PUB, "grain.jpg"), g, [cv2.IMWRITE_JPEG_QUALITY, 70])

print("aset Remotion siap:", sorted(os.listdir(PUB)))
