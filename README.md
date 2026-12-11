# Pabrik Motion

Bot Telegram yang membuat **video motion 2D vertikal (Shorts/Reels/TikTok)** untuk banyak akun sekaligus, lalu mengunggahnya ke YouTube, Facebook, Instagram, dan Threads milik akun itu.

- **Satu akun = satu email/orang.** Tiap akun memakai key & login platformnya sendiri (Google OAuth client, app Meta, app Threads).
- **Dikunci per akun:** niche (satu niche hanya untuk satu akun), suara narator + setelan intonasinya, gaya bicara narator.
- **Selalu berubah tiap video:** topik, pola naskah, rumus hook, gaya penjelasan, analogi, dan **Kartu Gaya** 13 sumbu (gaya gambar, palet, font, latar/tempat, ilustrasi, tokoh, proporsi, gerak, transisi, subtitle, layout, judul, kamera). Kartu baru wajib beda ≥7 sumbu dari 30 video terakhir akun itu dan ≥4 sumbu dari semua akun.
- **38 gaya gambar 2D** (sumbu ke-13 Kartu Gaya), semua digambar kode/OpenCV tanpa biaya: cartoon, anime-ish cel, chibi, cat air lembut, papercraft, cutout, flat, vector, motion graphics, whiteboard, hand-drawn, frame-by-frame, watercolor, sketsa pensil, komik, manga hitam-putih, storyboard, minimalis, vintage, rubber hose, siluet, wayang, kolase, boneka kertas, doodle, pixel art, retro CRT, explainer, buku anak, lukisan minyak, pastel, papan kapur, tinta (sumi-e), cel-shaded, parallax, 2.5D, lo-fi, dark fantasy. Gaya yang butuh warna/latar tertentu otomatis menyesuaikan (kapur → papan tulis, pixel → font pixel, wayang → lampu sorot). Judul & subtitle selalu digambar tajam di atas gaya.
- **Format Sketsa komedi ayam**: pemeran ayam original per akun, tiap ayam punya suara sendiri, dialog setup → eskalasi → punchline.
- **Suara dulu, baru render.** Timestamp ElevenLabs/fal dipakai langsung; suara upload dicocokkan ke naskah dengan Whisper (cadangan: jeda suara).
- **Iklan TikTok:** kirim foto produk + info/link + suara (rekaman sendiri atau suara AI) → video siap diunduh dan diupload manual.

## Pasang di VPS (Ubuntu/Debian, root)
Satu perintah (tempel di VPS, lalu isi GitHub token, token bot, dan ID Telegram):
```bash
read -rp "GitHub token: " GT; git -c http.extraHeader="Authorization: Basic $(printf 'x:%s' "$GT" | base64 -w0)" clone https://github.com/pujapujia/pabrik-motion.git /root/pabrik-motion && cd /root/pabrik-motion && GITHUB_TOKEN="$GT" bash pasang.sh
```
`pasang.sh` memasang ffmpeg, cairo, font Google (OFL), Python, model Whisper `small`, lalu menanyakan token bot, ID Telegram, dan GitHub token (untuk tombol 🔄 Update). Layanan systemd: `pabrik-motion`.

**Claude Code** wajib login di VPS: `curl -fsSL https://claude.ai/install.sh | bash`, lalu jalankan `claude` sekali dan login.

Update: ⚙️ Pengaturan → 🔄 Update, atau `bash pasang.sh --update && systemctl restart pabrik-motion`.

Uji mesin tanpa Claude/TTS: `.venv/bin/python -m examples.uji_render suara.mp3` → `data/uji/video.mp4`.

## Alur di Telegram
1. ⚙️ Pengaturan → 🔑 tambah **API key ElevenLabs** dan/atau **fal** (boleh banyak; dipakai bergiliran, key yang habis diparkir 6 jam).
2. ➕ Tambah akun → ketik email/nama akun.
3. Di menu akun:
   - 🎯 **Niche**: pilih dari 119 niche di 19 kategori atau ketik sendiri. Niche yang sudah dipakai akun lain tampil 🔒.
   - 🎙️ **Suara**: pilih suara ElevenLabs/fal + intonasi (stabil/ekspresif/santai/tenang/semangat). Bot mengirim contoh suara.
   - 🗣️ **Gaya narator**: 10 persona atau tulis sendiri.
   - ▶️ YouTube, 📘📸 FB + IG, 🧵 Threads: login dengan key akun itu (panduan di bawah).
   - Tombol 🟢/⚪ per platform: pilih platform mana yang dipakai (boleh YouTube saja, IG saja, dst).
   - ⏰ **Jadwal**: jam upload, mis. `08:00 12:00 17:00 20:00` = 4 video/hari, lalu nyalakan Otomatis. Video dibuat ±100 menit sebelum jam upload.
   - 📌 **Ciri tetap** (opsional): kunci satu gaya subtitle supaya penonton mengenali akunnya.
4. 🎬 **Buat video**: otomatis (Claude memilih topik di niche itu dan cek fakta), dari topik, dari naskah, atau dari suara upload (semua format: voice note, mp3, m4a, ogg, wav, 3gp, amr, video).
5. Video dikirim ke chat dengan tombol upload. Setelah sukses ke **semua** platform aktif, file video dihapus dari VPS (`HAPUS_SETELAH_UPLOAD=1`).

Judul, deskripsi, dan tag dibuat per platform: YouTube tag ≤ 500 karakter + 3–5 hashtag, Instagram maksimal 5 hashtag, Threads 1 tag, Facebook 3–5 hashtag. Semua harus sesuai isi video.

## Login platform per akun
**YouTube**: Google Cloud Console (pakai akun Google pemilik channel) → buat project → aktifkan *YouTube Data API v3* → OAuth consent screen (tambahkan email sebagai test user) → Credentials → OAuth client ID tipe **Desktop app** → download JSON. Di bot: akun → ▶️ YouTube → Login → kirim file JSON → buka link → izinkan → salin alamat `localhost` yang gagal dimuat → kirim ke bot.
> Project yang belum diaudit Google bisa mengunci upload jadi *private*. Kuota default: 100 upload/hari per project.

**Facebook + Instagram**: developers.facebook.com → Create App (tipe Business) → produk *Facebook Login for Business* → Valid OAuth Redirect URIs `https://localhost/` → salin App ID + App Secret. IG harus akun profesional yang tertaut ke Page. Di bot: akun → 📘📸 → Login → kirim `APP_ID APP_SECRET` → buka link → centang semua Page/IG → kirim alamat localhost → pilih Page.
Sekaligus dengan Threads: akun → 📘📸 → ⚡ FB + IG + Threads sekaligus → kirim `APP_ID APP_SECRET THREADS_APP_ID THREADS_APP_SECRET` → bot kirim 2 link berurutan.

**Threads**: app Meta dengan use case *Access the Threads API* → permission `threads_content_publish` → Redirect Callback `https://example.com/` → tambahkan akun sebagai Threads Tester dan terima undangan di aplikasi Threads. Di bot: akun → 🧵 → Login → kirim `THREADS_APP_ID THREADS_APP_SECRET` → buka link → kirim alamat example.com. Threads mengambil video dari URL publik: centang Facebook juga (pakai link Reel), atau isi `PUBLIK_URL=http://IP-VPS:8788` dan buka port itu.

Batas API per 24 jam: Facebook Reels 30, Instagram 50, Threads 250 per akun.

## Iklan
🛒 Buat iklan → kirim 1–6 foto → info produk (nama, harga, kelebihan, link) → kirim rekaman suara, atau pilih suara AI. Latar foto bisa dipotong otomatis dengan fal (⚙️ → ✂️). Hasil dikirim sebagai video + file untuk diunduh. Di TikTok, beri label **konten AI**.

## Musik & efek
⚙️ → 🎵 Musik latar → kirim file audio (bebas royalti/milik sendiri). Musik otomatis mengecil saat narator bicara. Efek pop/whoosh dibuat otomatis tanpa file.

## File besar
Bot Telegram biasa hanya bisa mengunduh file ≤ 20 MB. Untuk file besar, jalankan [Telegram Bot API server lokal](https://github.com/tdlib/telegram-bot-api), isi `TELEGRAM_API_URL=http://127.0.0.1:8081` dan `MAX_FILE_MB=2000`.

## Struktur
```
bot/     main.py (Telegram) akun.py upload.py youtube.py meta.py threads.py store.py
engine/  pipeline.py claude.py suara.py selaras.py audio.py gaya.py keys.py
engine/motion/  render.py elemen.py tokoh.py ikon.py latar.py tempat.py gaya_gambar.py kanvas.py   ← mesin 2D (cairo + OpenCV)
config/  gaya.json (13 sumbu Kartu Gaya) niche.json narator.json pola.json
skill/   SKILL.md (aturan konten; ikut dimuat ke prompt Claude)
```
Tambah palet/font/niche/persona/pola cukup edit file di `config/`.
