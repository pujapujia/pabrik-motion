"""Naskah + rencana adegan Arsip Sinematik dalam SATU panggilan Claude Code (`claude -p`).
Niche, persona narator, durasi & riwayat topik diambil dari akun bot, metadata upload ikut dibuat."""
import json
from .. import claude as C

TAG_EMOSI = ["curious", "excited", "whispers", "serious", "sad", "surprised", "dramatic", "calm", "mischievously", "sighs"]

PENYAMPAIAN = {
    "kronologi": "Kronologi menegangkan: jam/tanggal demi tanggal menuju klimaks.",
    "misteri": "Teka-teki: buka dengan pertanyaan, kumpulkan petunjuk, ungkap jawaban di akhir.",
    "fakta_kejutan": "Fakta mengejutkan bertubi-tubi, makin lama makin gila.",
    "mitos_fakta": "Mitos vs fakta: patahkan anggapan umum dengan bukti.",
    "perbandingan": "Perbandingan skala/ukuran/angka yang bikin kaget.",
    "kisah_tokoh": "Kisah satu orang: dari awal sampai momen penentu.",
    "asal_usul": "Asal-usul: bagaimana sesuatu bermula sampai jadi seperti sekarang.",
    "hitung_mundur": "Hitung mundur 3–5 hal, yang paling hebat di akhir.",
}

JENIS = {
    "foto": "foto asli besar dengan kamera 3D (kapal, gedung, hewan, tempat, benda, peristiwa). Isi: cari, label, gerak, suasana, guncang",
    "peta": "peta asli dengan titik lokasi / rute. Isi: tempat[{nama,lat,lon,utama}], rute(true/false), label",
    "dokumen": "arsip kertas: surat, koran lama, telegram, lukisan, poster lama, diagram lama. Isi: cari, label, kutipan",
    "angka": "angka besar + (opsional) grid titik bagian/total. Isi: nilai, awalan, akhiran, keterangan, bagian, total, label_bagian, label_sisa, cari(latar opsional)",
    "potret": "potret tokoh SEJARAH (sudah wafat, foto lama domain publik). Isi: cari, label{atas:nama, bawah:peran}",
    "perbandingan": "dua foto berdampingan. Isi: kiri{cari,label}, kanan{cari,label}, label",
    "timeline": "garis waktu 2–5 titik. Isi: titik_waktu[{tahun,teks}], cari(latar opsional), label",
    "penutup": "adegan akhir yang nendang. Isi: teks_besar(≤6 kata), cari(opsional), label",
}

CONTOH = {
    "judul": "Kapal yang Katanya Tak Bisa Tenggelam", "topik": "tenggelamnya Titanic 1912", "penyampaian": "kronologi", "suasana_musik": "tegang",
    "adegan": [
        {"tipe": "foto", "emosi": "curious", "narasi": "Kapal ini dijuluki tak bisa tenggelam.", "kata_kunci": ["tak", "bisa", "tenggelam"],
         "cari": "RMS Titanic 1912 photograph", "label": {"atas": "RMS TITANIC", "bawah": "Southampton, 1912"}, "gerak": "kiri", "suasana": "normal"},
        {"tipe": "peta", "emosi": "serious", "narasi": "Sepuluh April seribu sembilan ratus dua belas, ia berangkat dari Southampton menuju New York.",
         "kata_kunci": ["New", "York"], "tempat": [{"nama": "Southampton", "lat": 50.9, "lon": -1.4}, {"nama": "New York", "lat": 40.71, "lon": -74.0}],
         "rute": True, "label": {"atas": "10 APRIL 1912", "bawah": "pelayaran perdana"}},
        {"tipe": "angka", "emosi": "dramatic", "narasi": "Dua puluh sekocinya cuma muat seribu seratus tujuh puluh delapan orang.", "kata_kunci": ["sekocinya"],
         "bagian": 1178, "total": 2224, "label_bagian": "dapat kursi", "label_sisa": "tidak kebagian", "keterangan": "kursi sekoci / orang di kapal", "cari": "RMS Titanic"},
    ],
    "sumber": [{"klaim": "Titanic tenggelam 15 April 1912", "url": "https://..."}],
    "meta": {"yt_judul": "...", "yt_deskripsi": "...", "yt_tag": ["..."], "yt_hashtag": ["#..."], "ig_caption": "...", "ig_hashtag": ["#..."],
             "fb_caption": "...", "fb_hashtag": ["#..."], "threads_teks": "...", "threads_tag": "satukata"},
}


def prompt(akun, niche, mode, teks=None, fixed_lines=None, durasi=60):
    riw = akun.get("riwayat", {})
    topik_lama = [v.get("topik") for v in riw.get("video", []) if v.get("topik")][-50:]
    kata = int(durasi * 2.5)
    jenis = "\n".join(f"- {k}: {v}" for k, v in JENIS.items())
    peny = "\n".join(f"- {k}: {v}" for k, v in PENYAMPAIAN.items())
    if mode == "otomatis":
        tugas = (f"Pilih SENDIRI satu topik di niche ini yang bikin orang berhenti scroll — kejadian/fakta NYATA, spesifik, jarang diketahui, "
                 f"dan punya foto/arsip domain publik di Wikimedia Commons (foto lama, lukisan, peta, dokumen). Cek fakta dengan WebSearch.")
    elif mode == "topik":
        tugas = f"Buat video tentang arahan user ini (tetap di niche): <<<{teks}>>>. Cek fakta dengan WebSearch."
    elif mode == "naskah":
        tugas = f"Naskah dari user dipakai APA ADANYA (jangan ubah kata-katanya; boleh ubah angka jadi kata yang dibaca). Bagi per adegan & rancang visualnya:\n<<<\n{teks}\n>>>"
    else:  # suara sudah direkam
        tugas = ("Suara narator SUDAH direkam. Gabungkan kalimat-kalimat berikut ke field narasi tiap adegan SECARA BERURUTAN, "
                 "tanpa mengubah, menambah, atau membuang kata (boleh perbaiki ejaan salah dengar):\n" + "\n".join(f"{i}: {t}" for i, t in enumerate(fixed_lines)))
    return f"""Kamu sutradara + penulis naskah video pendek vertikal 9:16 (YouTube Shorts/Reels/TikTok) berbahasa Indonesia.
Gaya visual: "Arsip Sinematik (Hybrid Documentary)" — foto & arsip ASLI (domain publik) + peta + grafis spidol, kamera 3D.

# AKUN
Niche (TERKUNCI, jangan keluar dari niche ini): {niche['nama']} — kategori {niche['kategori']}.
Persona narator (TERKUNCI): {(akun.get('persona') or {}).get('teks', 'santai, jelas, memakai kamu')}
{("Topik yang SUDAH dibuat akun ini (jangan diulang, cari topik/sudut lain): " + "; ".join(topik_lama)) if topik_lama else ""}

# TUGAS
{tugas}

# ATURAN NASKAH
- Durasi ±{durasi} detik dibacakan: total narasi ±{kata} kata (boleh ±8%). Tulis angka sebagai kata yang dibaca (mis. "seribu sembilan ratus dua belas").
- Adegan 1 = HOOK ≤12 kata: bikin penasaran / kaget. Jangan buka dengan "Tahukah kamu", "Halo", "Di video ini".
- Pilih SATU cara penyampaian yang paling cocok dengan topik (field "penyampaian"):
{peny}
- Kalimat pendek, enak didengar, sesuai persona. Akhiri dengan kalimat penutup yang nendang (bukan ajakan subscribe).
- Fakta HARUS benar. Jangan mengarang angka/kutipan. Cantumkan sumber di field "sumber".
- Tiap adegan isi "emosi" (satu dari: {", ".join(TAG_EMOSI)}) sesuai isi kalimatnya, supaya intonasi narator hidup & tidak monoton.
- "kata_kunci": 1–3 kata yang PERSIS ada di narasi adegan itu, disorot kuning di layar.

# ATURAN VISUAL
- {max(6, int(durasi / 5.5))}–{max(8, int(durasi / 4.3))} adegan, masing-masing 1–2 kalimat (±3–7 detik). Minimal 4 jenis adegan berbeda; jangan dua "angka"/"peta" berturut-turut.
- Jenis adegan:
{jenis}
- "cari": kata kunci BAHASA INGGRIS yang spesifik untuk mencari foto domain publik di Wikimedia Commons/Openverse
  (contoh: "Eiffel Tower 1889 construction photograph", "Charles Lindbergh portrait 1927"). Jangan tokoh yang masih hidup, jangan logo merek.
- "label": pita arsip singkat {{"atas": ≤22 huruf, "bawah": ≤32 huruf (opsional)}} — tanggal, nama, tempat, atau angka penting.
- "gerak" foto: kiri | kanan | dorong | orbit | mundur (variasikan). "suasana": normal | malam | tegang | hangat.
- "guncang": true hanya untuk momen benturan/ledakan/kejutan besar (maks 1–2 kali).
- Peta: lat/lon yang benar; "utama": true untuk lokasi kejadian.
- Adegan terakhir sebaiknya "penutup".

# METADATA UPLOAD (field "meta")
yt_judul (≤70 huruf, memancing klik tapi jujur), yt_deskripsi (2–4 kalimat), yt_tag (5–10), yt_hashtag (3–5), ig_caption, ig_hashtag (3–5),
fb_caption, fb_hashtag (3–5), threads_teks (≤400 huruf), threads_tag (satu kata tanpa #).

Keluarkan HANYA JSON valid dengan bentuk seperti contoh ini (contoh dipotong):
{json.dumps(CONTOH, ensure_ascii=False)}
Field wajib: judul, topik, penyampaian, suasana_musik (tegang|misteri|haru|semangat|hangat|megah), adegan[], sumber[], meta{{}}."""


def rapikan(r):
    ad = []
    for a in r.get("adegan", []):
        if not isinstance(a, dict) or not (a.get("narasi") or "").strip(): continue
        a["tipe"] = a.get("tipe") if a.get("tipe") in JENIS else "foto"
        a["emosi"] = a.get("emosi") if a.get("emosi") in TAG_EMOSI else ""
        if isinstance(a.get("label"), str): a["label"] = {"atas": a["label"]}
        if a.get("label") and not a["label"].get("atas"): a.pop("label")
        kk = a.get("kata_kunci") or []
        a["kata_kunci"] = [str(x) for x in kk][:3] if isinstance(kk, list) else []
        ad.append(a)
    if not ad: raise RuntimeError("Claude tidak mengembalikan adegan.")
    r["adegan"] = ad
    r.setdefault("judul", "Video"); r.setdefault("topik", r["judul"]); r.setdefault("suasana_musik", "misteri")
    r["sumber"] = [s for s in (r.get("sumber") or []) if isinstance(s, dict)]
    m = r.setdefault("meta", {})
    m.setdefault("yt_judul", r["judul"][:95])
    m.setdefault("yt_deskripsi", r["judul"])
    for k in ("ig_caption", "fb_caption"): m.setdefault(k, m["yt_deskripsi"])
    m.setdefault("threads_teks", m["yt_judul"])
    for k in ("yt_tag", "yt_hashtag", "ig_hashtag", "fb_hashtag"):
        if not isinstance(m.get(k), list): m[k] = []
    return r


def buat(akun, niche, mode, teks=None, fixed_lines=None, durasi=60, progress=None):
    p = prompt(akun, niche, mode, teks, fixed_lines, durasi)
    tools = ["WebSearch", "WebFetch"] if mode in ("otomatis", "topik") else []
    try:
        return rapikan(C.extract_json(C._run(p, tools=tools)))
    except (ValueError, KeyError) as e:
        if progress: progress("✍️ Naskah diulang (JSON tidak valid)")
        return rapikan(C.extract_json(C._run(p + "\n\nPENTING: jawaban sebelumnya bukan JSON valid. Keluarkan JSON valid saja.", tools=tools)))
