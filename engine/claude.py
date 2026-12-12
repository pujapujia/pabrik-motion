"""Claude Code on the VPS (`claude -p`): ONE call per video returns script + storyboard + per-platform metadata.
The code (not Claude) picks the pattern, hook formula and explanation style so variety is guaranteed."""
import json, os, random, re, shutil, subprocess
from .motion.elemen import JENIS
from .motion.ikon import IKON
from .motion.tokoh import POSES, MOODS, PROPS
from . import gaya as G

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLA = json.load(open(os.path.join(ROOT, "config", "pola.json")))
SKILL = open(os.path.join(ROOT, "skill", "SKILL.md"), encoding="utf-8").read().split("---", 2)[-1]
KATA_PER_DETIK = 2.3
LARANGAN_BUKA = ["hai guys", "halo semua", "halo guys", "di video kali ini", "di video ini", "selamat datang", "tahu nggak", "tau nggak", "kalian tahu"]


def _run(prompt, tools=None, timeout=1500):
    exe = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    if not os.path.exists(exe):
        raise RuntimeError("Claude Code belum terpasang/login di VPS. Jalankan `claude` sekali di VPS lalu login.")
    cmd = [exe, "-p", "--output-format", "json"]
    if tools: cmd += ["--allowedTools", ",".join(tools)]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    if r.returncode != 0: raise RuntimeError(f"claude gagal: {(r.stderr or r.stdout)[-600:]}")
    try:
        js = json.loads(r.stdout); txt = js.get("result", "")
        if js.get("is_error"): raise RuntimeError(txt[:600])
    except json.JSONDecodeError:
        txt = r.stdout
    return txt


def extract_json(txt):
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    s = m.group(1) if m else txt[txt.find("{"): txt.rfind("}") + 1]
    return json.loads(s)


# ---------------------------------------------------------------- variety picks
def pilih_variasi(riw, rnd=None):
    """riw: account history dict. Avoid the last few patterns/hooks/styles of this account."""
    rnd = rnd or random.Random()
    def pick(kind, n_avoid):
        used = [h.get(kind) for h in riw.get("video", [])[-n_avoid:]]
        opts = [o for o in POLA[kind] if o["id"] not in used] or POLA[kind]
        return rnd.choice(opts)
    return {"pola": pick("pola", 4), "hook": pick("hook", 5), "penjelasan": pick("penjelasan", 3)}


ELEMEN_DOC = f"""
Elemen (field "jenis"), semua opsional selain jenis; "cue" = kata di kalimat saat elemen muncul:
- peta {{fokus: ["nama negara", ...], wilayah: "dunia|asia_tenggara|asia|asia_timur|asia_selatan|eropa|afrika|timur_tengah|amerika_utara|amerika_selatan|oseania|pasifik", sorot: [{{negara, warna: aksen|aksen2|merah|hijau|biru|kuning}}], label: [{{negara, teks}} atau {{lat, lon, teks}}], pin: [{{lat, lon, teks}}], rute: [[[lat,lon],[lat,lon],...]], zoom_dari: "dunia" atau null}}
    → PETA ASLI (bentuk negara sungguhan). Otomatis zoom dari dunia ke fokus, negara di `sorot` diwarnai. WAJIB untuk semua kalimat soal negara, benua, kota, lokasi, jarak, rute, perbatasan. Nama negara boleh bahasa Indonesia/Inggris.
- foto_asli {{cari: "giraffe savanna" (BAHASA INGGRIS, 2-4 kata spesifik), tampil: kartu|penuh, label: "maks 4 kata (opsional)", emoji: "🦒" (WAJIB, cadangan kalau foto tidak ketemu)}}
    → FOTO ASLI bebas copyright (domain publik/CC0, dicari & diunduh otomatis). kartu = foto berbingkai di tengah; penuh = foto memenuhi layar di belakang judul (dramatis).
- benda {{emoji: "🦒" atau nama Inggris "giraffe", jumlah: 1-120, coret: N, label, gerak: napas|goyang|melayang|putar|diam, masuk: muncul|kiri|kanan}}
    → ILUSTRASI ASLI flat berwarna (hewan, makanan, kendaraan, bangunan, alat, orang, olahraga, alam, benda apa pun yang ada emojinya). jumlah>1 = grid berisi N buah (pas untuk "26 kali", "100 orang"), coret = N terakhir dicoret silang merah.
    Perbandingan ukuran: {{jenis:"benda", items: [{{emoji:"🧍", label:"1,7 m", skala:1.7}}, {{emoji:"🦒", label:"5,5 m", skala:5.5}}]}} → digambar sesuai skala asli.
- bendera {{negara: "Jepang" atau ["Indonesia","Jepang"], label}} → bendera asli berkibar.
- gambar {{svg: "<svg viewBox='0 0 800 800' ...>...</svg>", label: "maks 4 kata (opsional)", masuk: muncul|kiri|kanan|naik, gerak: napas|goyang|melayang|putar|diam}}
    → hanya untuk diagram/skema/adegan khusus yang TIDAK bisa pakai peta/benda/bendera. Kamu menggambar SVG 2D flat (lihat ATURAN GAMBAR). JANGAN pernah menggambar peta atau hewan/benda umum pakai SVG.
- judul {{text, ukuran: besar|sedang|kecil, warna: biasa|aksen|redup}}  → zona atas
- sorot {{text, warna: aksen|aksen2}}  → label/pill zona atas
- harga {{coret: "Rp150.000", harga: "Rp99.000"}}  → iklan
- angka {{text: "1%", sub: "sehari"}}  → angka raksasa
- hitung {{dari, ke, desimal, awalan: "Rp", akhiran: "", sub, lama: detik}}  → angka berjalan
- tokoh {{pose, mood, prop, pikiran: "teks gelembung", hadap: kanan|kiri, skala}}
    pose: {", ".join(POSES)} | mood: {", ".join(MOODS)} | prop: {", ".join(PROPS)}
- ikon {{nama, label, teks (angka utk kalender)}}  nama: {", ".join(IKON)}
- grafik {{bentuk: naik|turun|kurva_majemuk|datar_lalu_naik, nilai: [angka...] (opsional, data asli), label_awal, label_akhir, tokoh_jalan: true|false, lama}}
- batang {{items: [{{label, nilai, teks}}] (≤5), sorot: index}}  → perbandingan
- daftar {{items: ["..."] (≤5), cues: ["kata", ...], mundur: true|false}}
- versus {{kiri: {{judul, ikon}}, kanan: {{judul, ikon}}}}
- kutipan {{text, oleh}}  → kata-kata
- foto {{src: "foto1"}}  → hanya iklan, foto dari user
- progres {{nilai: 0..1, label}}
- kerumunan {{n: 3..6, cue_berhenti: "kata"}}  → banyak orang, sebagian berhenti
- linimasa {{items: ["..."] (≤5), cues: [...]}}
- stempel {{text}}  → cap miring di atas visual
JANGAN isi "lokasi": latar sinematik (cahaya, partikel, bayangan) sudah otomatis dari palet video.
Tata letak otomatis: judul/sorot/harga di atas, maks 2 visual di tengah (tokoh + 1 visual = berdampingan), stempel di atas visual.

ATURAN VISUAL (riset retensi Shorts: visual berganti tiap 2-4 detik dan HARUS menunjukkan persis yang diucapkan; visual generik malah bikin orang pergi):
- Satu adegan per 1 kalimat (maks 2 kalimat pendek). Video 60 detik = 14-22 adegan.
- SUSUNAN TIAP ADEGAN (gaya video explainer sinematik): `judul` = headline pendek berisi inti/angka (mis. "828 METER", "12 DETIK", "TERLALU LAMA KUAT", maks 4 kata, warna aksen untuk angka),
  opsional 1 `sorot` = label kecil penjelas (mis. "gedung tertinggi dunia"), lalu 1 VISUAL UTAMA BESAR. Maks 3 elemen per adegan; jangan menumpuk banyak visual kecil.
- FOTO ASLI DULU: kalau kalimat menyebut sesuatu yang NYATA dan bisa difoto (hewan, tumbuhan, tempat, bangunan/monumen, kendaraan, makanan, alam, benda nyata, peristiwa alam),
  visual utamanya `foto_asli` (sekitar separuh adegan video; 1 dari 3 foto pakai tampil penuh). `cari` dalam bahasa Inggris dan spesifik ("burj khalifa dubai", "great white shark", "steam locomotive", "rice field bali").
  Topik SEJARAH / zaman dulu (sebelum ~1950): cari lukisan, ukiran, atau foto lama domain publik, tulis jelas di `cari` ("victorian london workers engraving",
  "18th century factory painting", "old steam train 1900 photo"). Tokoh sejarah yang wafat lebih dari 100 tahun lalu boleh (potret/lukisan lamanya).
  JANGAN cari foto orang yang masih hidup/selebriti, logo, merek, karakter film/kartun, atau screenshot. Selalu isi `emoji` cadangan.
  `benda.emoji` HANYA satu karakter emoji (🦒), bukan kalimat; kalau butuh gambar nyata yang spesifik, pakai `foto_asli`.
- Selain itu (konsep, perasaan, angka/hitungan, perbandingan ukuran, uang, waktu), VISUAL UTAMA pakai `benda` dengan KARAKTER EMOJI yang paling pas (lebih andal daripada nama): hewan 🦈🦒🐘, pohon/tumbuhan 🌳🌴🌵🌻, bangunan 🏢🏛️🕌🏰🏠🗼,
  kendaraan 🚗🚌✈️🚀🚢🚂🏍️🚲, makanan 🍔🍚🍕☕, tubuh 🧠❤️🫁🦷👁️, alam/cuaca ☀️🌙🌋⛰️🌊⚡🔥, benda/alat 📱💻⌚🔑💰💡📚⏳, olahraga ⚽🏀🏆, orang & emosi 😫😊😱🤔🏃🧍💪.
  Semua niche (motivasi, keuangan, kesehatan, sejarah, hewan, teknologi, dll.) wajib begini: perasaan → wajah emoji, uang → 💰💵🪙, waktu → ⏳⏰📅, ide → 💡🧠.
- Hampir setiap adegan wajib punya 1 visual yang nyambung langsung dengan kalimatnya: biasanya `gambar`, atau grafik/batang/angka/hitung kalau isinya data asli.
  Utamakan GAMBAR ASLI: negara/lokasi/jarak → `peta`; hewan/benda/makanan/kendaraan/bangunan/orang → `benda`; negara sebagai identitas → `bendera`; angka banyak benda → `benda` dengan jumlah; data → grafik/batang/angka; proses/skema → `gambar` (SVG).
  Contoh: "jerapah setinggi 5 meter" → benda items manusia vs jerapah; "Rusia negara terluas" → peta fokus Rusia; "gagal 26 kali" → benda 🏀 jumlah 26 coret 26.
- Variasikan JENIS visual sepanjang video, jangan itu-itu saja: benda/hewan close-up, diagram berlabel dengan panah, penampang/bagian dalam, peta/lokasi dengan penanda,
  perbandingan ukuran (A di samping B), proses/alur, sebelum vs sesudah, kumpulan banyak benda untuk angka, linimasa, zoom ke detail.
- `tokoh` digambar sebagai wajah emoji sesuai mood/pose; pakai hanya untuk emosi/orang, paling banyak 1 dari 4 adegan.
- ADEGAN PERTAMA (detik 0-2, sudah tampil di frame pertama): wajib visual besar yang bikin penasaran (gambar subjek yang aneh/mengejutkan,
  angka besar, atau perbandingan yang janggal) + sorot berisi pertanyaan atau angka. Jangan cuma teks judul.
- PENUTUP LOOP: kalimat terakhir dibuat mengalir balik ke kalimat pertama (kalau video diulang, terdengar nyambung), dan gambar adegan terakhir
  mirip gambar adegan pertama. Jangan menutup dengan "sekian", "terima kasih sudah menonton", atau ajakan follow.
- Efek suara: tiap elemen boleh punya "sfx": pop|tik|wus|ding|naik|tap|kejut|tanpa. Default sudah otomatis (gambar=tap, angka=ding, grafik=naik).
  Pakai "kejut" hanya untuk 1-2 fakta paling mengejutkan, "tanpa" untuk adegan tenang.
- Judul adegan pendek (maks 5 kata) dan tidak mengulang kalimat narasi; subtitle sudah menampilkan narasinya.

ATURAN GAMBAR (SVG):
- viewBox 800x800 (atau 800x600 untuk diagram/peta lebar), latar TRANSPARAN (jangan rect penuh), gaya flat 2D: bentuk tegas, garis tepi gelap 4-8px, tanpa foto, tanpa <image>, tanpa script.
- Warna: warna alami subjek (jerapah kuning-coklat, laut biru) + aksen dari palet video. Kontras jelas.
- Bentuk dibuat dari path/ellipse/rect/polygon, 15-60 bentuk, cukup detail agar langsung dikenali (hewan punya kepala, mata, kaki, pola khas; peta punya garis pantai yang mirip aslinya).
- Teks di dalam SVG hanya label pendek (font-family sans-serif, font-size minimal 64, tebal) dengan panah/garis penunjuk; maks 4 label per gambar; jangan paragraf.
- Setiap gambar berbeda; jangan menyalin gambar adegan lain.
"""

SKEMA = """
Kembalikan SATU objek JSON saja (tanpa penjelasan lain):
{
 "judul": "judul internal",
 "topik": "topik singkat (untuk riwayat)",
 "analogi": "perumpamaan utama yang dipakai, atau ''",
 "hook_kandidat": ["...", "...", "..."], "hook_terpilih": 0,
 "lines": [{"text": "kalimat tampil", "ucap": "kalimat dibaca TTS"}],
 "sumber": [{"klaim": "...", "url": "https://..."}],
 "adegan": [{"dari_baris": 0, "lokasi": "kafe", "elemen": [ {...}, ... ]}],
 "mood": ["kata mood"],
 "meta": {
   "yt_judul": "...", "yt_deskripsi": "...", "yt_tag": ["..."], "yt_hashtag": ["#..."],
   "ig_caption": "...", "ig_hashtag": ["#..."], "fb_caption": "...", "fb_hashtag": ["#..."],
   "threads_teks": "...", "threads_tag": "satukata"
 }
}
lines[0].text = hook_kandidat[hook_terpilih]. adegan[0].dari_baris = 0. dari_baris naik berurutan, menunjuk index lines.
"""


def _tokoh_desc(kartu):
    t = kartu.get("tokoh", "hoodie")
    return {"hoodie": "anak muda ber-hoodie", "kemeja": "pekerja berkemeja & dasi", "rambut_panjang": "perempuan berambut panjang",
            "hijab": "perempuan berhijab", "kakek": "kakek berkacamata", "anak": "anak kecil", "maskot_bulat": "maskot bulat lucu",
            "maskot_koin": "maskot koin emas", "tanpa": "TANPA tokoh (pakai ikon/grafik/teks saja; elemen tokoh akan diganti ikon)"}.get(t, t)


def _palet(kartu):
    p = G.get("palet", kartu.get("palet", ""))
    return f"Palet video: latar {p['bg']}, teks {p['ink']}, aksen {p['acc']}, aksen2 {p['acc2']} (gambar harus kontras dengan latar {p['bg']})."


def prompt_konten(akun, niche, var, kartu, mode, teks=None, fixed_lines=None, durasi=60):
    riw = akun.get("riwayat", {})
    topik_lama = [v.get("topik") for v in riw.get("video", [])][-50:]
    analogi_lama = [v.get("analogi") for v in riw.get("video", []) if v.get("analogi")][-30:]
    kata = int(durasi * KATA_PER_DETIK)
    p = ["Kamu penulis naskah + sutradara video motion 2D vertikal 9:16 berbahasa Indonesia.", SKILL,
         f"\n# AKUN\nNiche (TERKUNCI, jangan keluar dari niche ini): {niche['nama']} — kategori {niche['kategori']}.",
         f"Persona narator (TERKUNCI): {akun.get('persona', {}).get('teks', 'santai, jelas, memakai kamu')}",
         f"Tokoh di video ini: {_tokoh_desc(kartu)}. Gaya visual: gerak {kartu.get('gerak')}, layout {kartu.get('layout')}. {_palet(kartu)}",
         f"\n# VARIASI WAJIB UNTUK VIDEO INI\n- Pola naskah: {var['pola']['teks']}\n- Rumus hook: {var['hook']['teks']}\n- Gaya penjelasan: {var['penjelasan']['teks']}",
         ("- Topik yang SUDAH dibuat akun ini (jangan diulang, cari sudut lain): " + "; ".join(t for t in topik_lama if t)) if topik_lama else "",
         ("- Analogi yang sudah dipakai (jangan dipakai lagi): " + "; ".join(analogi_lama)) if analogi_lama else ""]
    if mode == "otomatis":
        p.append(f"\n# TUGAS\nPilih SATU topik menarik di niche ini (boleh dari yang sedang ramai—cek WebSearch). Tulis naskah ±{durasi} detik (±{kata} kata). Cek fakta.")
    elif mode == "topik":
        p.append(f"\n# TUGAS\nBuat video ±{durasi} detik (±{kata} kata) tentang arahan user ini (tetap di niche): <<<{teks}>>>. Cek fakta.")
    elif mode == "naskah":
        p.append("\n# TUGAS\nNaskah dari user dipakai APA ADANYA (pecah per kalimat ke lines; ucap = versi TTS; jangan ubah isi). Buat adegan + metadata.\n<<<\n" + teks + "\n>>>")
    elif mode == "suara":
        p.append("\n# TUGAS\nSuara sudah direkam. lines FIXED: jumlah & urutan sama persis; text boleh memperbaiki salah dengar transkrip tanpa mengubah makna; ucap = text.\n"
                 "Baris:\n" + "\n".join(f"{i}: {t}" for i, t in enumerate(fixed_lines)))
    p += ["\n# ELEMEN VISUAL" + ELEMEN_DOC, "# FORMAT" + SKEMA]
    return "\n".join(x for x in p if x)


def prompt_sketsa(akun, niche, var, kartu, mode, teks=None, durasi=60):
    riw = akun.get("riwayat", {})
    topik_lama = [v.get("topik") for v in riw.get("video", [])][-50:]
    kata = int(durasi * KATA_PER_DETIK)
    cast = "\n".join(f"- id `{p['id']}`: {p['nama']} — {p.get('sifat') or 'sifat bebas, konsisten tiap episode'}" for p in akun.get("pemeran", []))
    p = ["Kamu penulis + sutradara SKETSA KOMEDI animasi 2D vertikal 9:16 berbahasa Indonesia. Pemerannya AYAM kartun original yang saling ngobrol.",
         SKILL,
         "\n# GAYA SKETSA",
         "- Komedi kehidupan sehari-hari orang Indonesia: relatable, observasional, sindiran halus terhadap kebiasaan (bukan menghina orang/kelompok).",
         "- Struktur: situasi biasa (0-5 dtk) → makin absurd/eskalasi → punchline atau twist di baris terakhir. Boleh callback lelucon awal.",
         "- Dialog pendek dan natural (bahasa santai sopan: gue/lo atau aku/kamu sesuai sifat tokoh), 8-16 baris, satu baris = satu ucapan.",
         "- Tetap di niche akun; kalau ada fakta/angka harus benar (cek WebSearch). Sisipkan satu pelajaran kecil kalau niche-nya edukasi.",
         "- ORISINAL: jangan meniru tokoh, nama, slogan, atau lelucon kreator lain (Tekotok, dll). Tanpa SARA, politik praktis, body shaming, kekerasan.",
         f"\n# AKUN\nNiche (TERKUNCI): {niche['nama']} — kategori {niche['kategori']}.\nPemeran tetap (pakai id ini di speaker & elemen tokoh):\n{cast}",
         _palet(kartu),
         "- speaker 'narator' boleh dipakai maksimal 1-2 baris (pembuka/penutup)." if akun.get("narator") else "- Semua baris diucapkan pemeran (tanpa narator).",
         f"\n# VARIASI\n- Rumus hook: {var['hook']['teks']}",
         ("- Topik yang SUDAH dibuat (jangan diulang): " + "; ".join(t for t in topik_lama if t)) if topik_lama else ""]
    if mode == "otomatis": p.append(f"\n# TUGAS\nBuat SATU episode ±{durasi} detik (±{kata} kata dialog). Boleh dari kejadian yang sedang ramai (cek WebSearch) asal di niche ini.")
    elif mode == "topik": p.append(f"\n# TUGAS\nBuat episode ±{durasi} detik tentang: <<<{teks}>>>")
    else: p.append("\n# TUGAS\nPakai naskah user APA ADANYA (format 'Nama: kalimat'; petakan nama ke id pemeran):\n<<<\n" + (teks or "") + "\n>>>")
    p += ["\n# ELEMEN VISUAL" + ELEMEN_DOC +
          "\nKHUSUS SKETSA: tokoh WAJIB pakai field \"pemeran\": \"<id>\" (yang sedang bicara harus ada di adegan). 1-3 pemeran per adegan; "
          "ganti adegan tiap 1-3 baris; pakai lokasi yang cocok; sorot/stempel untuk momen lucu; pose & mood mengikuti emosi baris.",
          "# FORMAT" + SKEMA.replace('"lines": [{"text": "kalimat tampil", "ucap": "kalimat dibaca TTS"}]',
                                     '"lines": [{"speaker": "<id pemeran atau narator>", "text": "kalimat tampil", "ucap": "kalimat dibaca TTS", "jeda": 0.3}]')]
    return "\n".join(x for x in p if x)


def prompt_iklan(info, fotos, fixed_lines=None, durasi=35, kartu=None):
    kata = int(durasi * KATA_PER_DETIK)
    p = ["Kamu copywriter + sutradara iklan video vertikal 9:16 TikTok berbahasa Indonesia (motion 2D).", SKILL,
         f"\n# PRODUK\nInfo dari user: <<<{info or '(tidak ada; lihat foto)'}>>>",
         "Foto produk (buka dengan Read untuk melihatnya): " + ", ".join(f"{os.path.basename(f)} → pakai src \"{os.path.splitext(os.path.basename(f))[0]}\"" for f in fotos),
         f"Tokoh: {_tokoh_desc(kartu or {})}. {_palet(kartu) if kartu else ''}"]
    if fixed_lines:
        p.append("\n# TUGAS\nSuara iklan sudah direkam. lines FIXED (jumlah & urutan sama; boleh perbaiki salah dengar; ucap = text). Buat adegan yang menonjolkan foto produk.\nBaris:\n" +
                 "\n".join(f"{i}: {t}" for i, t in enumerate(fixed_lines)))
    else:
        p.append(f"\n# TUGAS\nTulis naskah iklan ±{durasi} detik (±{kata} kata) mengikuti struktur iklan di aturan. Pakai foto produk di ≥ separuh adegan.")
    p += ["\n# ELEMEN VISUAL" + ELEMEN_DOC, "# FORMAT" + SKEMA]
    return "\n".join(p)


# ---------------------------------------------------------------- quality gate
def periksa(plan, niche=None, durasi=60, fixed_n=None, pemeran=None):
    err = []
    lines = plan.get("lines") or []
    if not lines: return ["lines kosong"]
    if pemeran:
        ids = set(pemeran) | {"narator"}
        bad = sorted({l.get("speaker") for l in lines if l.get("speaker") not in ids}, key=str)
        if bad: err.append(f"speaker tidak dikenal: {bad}; pakai salah satu {sorted(ids)}")
        if len(lines) < 6: err.append("sketsa minimal 6 baris dialog")
    if fixed_n is not None and len(lines) != fixed_n: err.append(f"jumlah lines harus {fixed_n}, bukan {len(lines)}")
    nw = sum(len(l.get("text", "").split()) for l in lines)
    if fixed_n is None and not (durasi * KATA_PER_DETIK * 0.7 <= nw <= durasi * KATA_PER_DETIK * 1.3):
        err.append(f"panjang naskah {nw} kata; target ±{int(durasi * KATA_PER_DETIK)}")
    h = lines[0].get("text", "").lower()
    if fixed_n is None:
        if len(h.split()) > 14: err.append("kalimat hook lebih dari 14 kata")
        if any(h.startswith(x) or x in h[:30] for x in LARANGAN_BUKA): err.append("hook dibuka dengan basa-basi yang dilarang")
    if niche and niche.get("butuh_sumber") and fixed_n is None and not plan.get("sumber"): err.append("niche ini wajib mencantumkan sumber fakta")
    ad = plan.get("adegan") or []
    if not ad or int(ad[0].get("dari_baris", -1)) != 0: err.append("adegan[0].dari_baris harus 0")
    last = -1
    for a in ad:
        d = int(a.get("dari_baris", 0))
        if d <= last and a is not ad[0]: err.append("dari_baris harus naik"); break
        if d >= len(lines): err.append("dari_baris melebihi jumlah lines"); break
        last = d
    VIS = ("gambar", "foto_asli", "peta", "benda", "bendera", "grafik", "batang", "foto", "hitung", "angka", "versus", "linimasa")
    if ad and not pemeran and not any(e.get("jenis") in VIS for e in ad[0].get("elemen", [])):
        err.append("adegan pertama wajib punya visual besar pemancing penasaran (gambar/angka), bukan cuma judul")
    if ad and not pemeran:
        if len(ad) < max(5, int(len(lines) * 0.6)): err.append(f"adegan terlalu sedikit ({len(ad)} untuk {len(lines)} kalimat); buat satu adegan per kalimat")
        vis = sum(1 for a in ad if any(e.get("jenis") in VIS for e in a.get("elemen", [])))
        if vis < len(ad) * 0.85: err.append(f"hanya {vis} dari {len(ad)} adegan punya visual isi (wajib hampir semua); tambahkan visual yang sesuai kalimatnya (peta/benda/bendera/grafik, atau gambar SVG untuk diagram)")
    rusak = []
    for i, a in enumerate(ad):
        for e in a.get("elemen", []):
            if e.get("jenis") == "gambar" and not _svg_ok(e.get("svg", "")): rusak.append(i)
    if rusak: err.append(f"SVG rusak/tidak valid di adegan {sorted(set(rusak))[:8]}")
    m = plan.get("meta") or {}
    if not m.get("yt_judul"): err.append("meta.yt_judul kosong")
    return err


def _svg_ok(svg):
    from .motion.elemen import bersihkan_svg
    import xml.etree.ElementTree as ET
    svg = bersihkan_svg(svg)
    if not svg: return False
    try: ET.fromstring(svg); return True
    except ET.ParseError: return False


def rapikan(plan):
    """Auto-fix small mistakes instead of failing."""
    for l in plan.get("lines", []):
        l["text"] = re.sub(r"\s+", " ", l.get("text", "")).strip(); l["ucap"] = re.sub(r"\s+", " ", l.get("ucap") or l["text"]).strip()
    for a in plan.get("adegan", []):
        ok = []
        for e in a.get("elemen", []):
            j = e.get("jenis")
            if j not in JENIS: continue
            if j == "ikon" and e.get("nama") not in IKON: e["nama"] = "bintang"
            if j == "foto_asli":
                e.pop("_path", None)
                if not str(e.get("cari") or "").strip(): e["jenis"] = "benda"; e["emoji"] = e.get("emoji") or "❓"
            if j == "tokoh":
                if e.get("pose") not in POSES: e["pose"] = "idle"
                if e.get("mood") not in MOODS: e["mood"] = "neutral"
                if e.get("prop") and e["prop"] not in PROPS: e.pop("prop")
            ok.append(e)
        a["elemen"] = ok
    m = plan.setdefault("meta", {})
    m["yt_judul"] = (m.get("yt_judul") or plan.get("judul", "Video"))[:95]
    m["ig_hashtag"] = [h if h.startswith("#") else "#" + h for h in (m.get("ig_hashtag") or [])][:5]
    m["yt_hashtag"] = [h if h.startswith("#") else "#" + h for h in (m.get("yt_hashtag") or [])][:5]
    m["fb_hashtag"] = [h if h.startswith("#") else "#" + h for h in (m.get("fb_hashtag") or [])][:5]
    tags, tot = [], 0
    for t in m.get("yt_tag") or []:
        t = t.strip().lstrip("#")
        c = len(t) + (2 if " " in t else 0) + 1
        if t and tot + c <= 480: tags.append(t); tot += c
    m["yt_tag"] = tags
    m["threads_tag"] = re.sub(r"[^0-9A-Za-z]", "", (m.get("threads_tag") or "").lstrip("#"))[:50]
    return plan


def buat_rencana(prompt, niche=None, durasi=60, fixed_n=None, tools=("WebSearch", "WebFetch", "Read"), progress=None, pemeran=None):
    plan = extract_json(_run(prompt, tools=list(tools)))
    plan = rapikan(plan); err = periksa(plan, niche, durasi, fixed_n, pemeran)
    if err:
        if progress: progress("✍️ Naskah diperbaiki: " + "; ".join(err)[:120])
        ringkas = json.loads(json.dumps(plan))
        for a in ringkas.get("adegan", []):
            for e in a.get("elemen", []):
                if e.get("jenis") == "gambar": e["svg"] = "(svg %d karakter)" % len(e.get("svg", ""))
        fix = prompt + "\n\n# REVISI\nJSON sebelumnya (SVG diringkas; tulis ulang SVG lengkap di jawabanmu):\n" + json.dumps(ringkas, ensure_ascii=False)[:20000] + "\n\nMasalah yang WAJIB diperbaiki:\n- " + "\n- ".join(err) + "\nKembalikan JSON lengkap yang sudah diperbaiki."
        plan = rapikan(extract_json(_run(fix, tools=list(tools))))
        err = periksa(plan, niche, durasi, fixed_n, pemeran)
        if fixed_n is not None and len(plan.get("lines", [])) != fixed_n: raise RuntimeError("Claude mengubah jumlah baris suara.")
        if err: print("peringatan kualitas:", err)
    return plan
