"""Alur Arsip Sinematik untuk satu video akun: naskah → suara (emosi per adegan) → sinkron → aset asli → render.
Mengembalikan dict yang sama dengan pipeline.konten() supaya kirim Telegram, upload & jadwal bot tetap jalan."""
import json, os, time
from .. import selaras as S, suara as V, audio as A
from . import naskah as N, suara as SU, sinkron as SK, aset as AS, peta as PT, musik as MU, render as R


def _p(progress, txt):
    if progress: progress(txt)


def _cek(cancel):
    if cancel and cancel(): raise RuntimeError("Dibatalkan.")


def _num(x):
    try: return float(str(x).replace(",", "."))
    except Exception: return None


def _gambar(item):
    g = {"src": R.url(os.path.join(AS.BANK, item["file"])), "w": item["w"], "h": item["h"]}
    for k in ("fg", "bg"):
        if item.get(k): g[k] = R.url(os.path.join(AS.BANK, item[k]))
    bl = AS.pastikan_blur(os.path.join(AS.BANK, item.get("bg") or item["file"]))
    if bl: g["blur"] = R.url(bl)
    return g


def bangun_adegan(adegan, job, progress=None):
    dipakai, sumber, out = set(), [], []
    terakhir = foto_pertama = None
    for i, a in enumerate(adegan):
        _p(progress, f"🖼️ Aset asli adegan {i + 1}/{len(adegan)}: {(a.get('cari') or a['tipe'])[:60]}")
        tipe = a["tipe"]
        x = {"tipe": tipe, "mulai": a["mulai"], "selesai": a["selesai"]}
        for k in ("label", "gerak", "suasana", "kutipan", "keterangan", "awalan", "akhiran", "label_bagian", "label_sisa", "teks_besar"):
            if a.get(k): x[k] = a[k]
        if a.get("guncang"): x["guncang"] = round((a["selesai"] - a["mulai"]) * 0.45, 2)

        def ambil(q, jenis, ulang=False):
            if ulang: return AS.gambar_untuk(q, "foto", set()) or foto_pertama
            it = AS.gambar_untuk(q, jenis, dipakai)
            if it:
                dipakai.add(it["file"])
                sumber.append({"adegan": i + 1, "judul": it.get("judul"), "url": it.get("sumber"), "lisensi": it.get("lisensi"), "penulis": it.get("penulis")})
            return it

        if tipe == "peta":
            tempat = [t for t in (a.get("tempat") or []) if _num(t.get("lat")) is not None and _num(t.get("lon")) is not None]
            for t in tempat: t["lat"], t["lon"] = _num(t["lat"]), _num(t["lon"])
            if tempat:
                fp = os.path.join(job, f"arsip_peta_{i:02d}.png")
                pt = PT.gambar(tempat, fp)
                info = {"src": R.url(fp), "w": pt["w"], "h": pt["h"], "titik": pt["titik"]}
                if a.get("rute") and len(pt["titik"]) > 1: info["rute"] = PT.rute(pt["titik"])
                utama = [p for p in pt["titik"] if p["utama"]] or pt["titik"][-1:]
                info["fokus"] = [utama[0]["x"], utama[0]["y"]]
                x["peta"] = info; out.append(x); continue
            tipe = x["tipe"] = "foto"
        if tipe == "perbandingan":
            ki, ka = a.get("kiri") or {}, a.get("kanan") or {}
            gi, ga = ambil(ki.get("cari"), "foto"), ambil(ka.get("cari"), "foto")
            if gi and ga:
                x["kiri"] = {**_gambar(gi), "label": ki.get("label", "")}; x["kanan"] = {**_gambar(ga), "label": ka.get("label", "")}
                out.append(x); continue
            tipe = x["tipe"] = "foto"
            if gi or ga:
                terakhir = gi or ga; foto_pertama = foto_pertama or terakhir
                x["gambar"] = _gambar(terakhir); out.append(x); continue
            a["cari"] = a.get("cari") or ki.get("cari") or ka.get("cari")
        if tipe == "angka":
            for k in ("nilai", "bagian", "total"):
                v = _num(a.get(k))
                if v is not None: x[k] = v
            it = ambil(a.get("cari"), "foto", ulang=True) if a.get("cari") else foto_pertama
            if it: x["gambar"] = _gambar(it)
            out.append(x); continue
        if tipe == "timeline":
            x["titik_waktu"] = [{"tahun": str(t.get("tahun", "")), "teks": str(t.get("teks", ""))} for t in (a.get("titik_waktu") or [])][:5]
            it = ambil(a.get("cari"), "foto", ulang=True) if a.get("cari") else None
            if it: x["gambar"] = _gambar(it)
            out.append(x); continue
        if tipe == "penutup":
            it = (ambil(a.get("cari"), "foto", ulang=True) if a.get("cari") else None) or foto_pertama or terakhir
            if it: x["gambar"] = _gambar(it)
            out.append(x); continue
        it = ambil(a.get("cari"), tipe) if a.get("cari") else None
        if it:
            x["gambar"] = _gambar(it)
            if tipe == "foto": terakhir = it
            if tipe in ("foto", "potret"): foto_pertama = foto_pertama or it
        elif terakhir or foto_pertama:      # foto tidak ketemu: pakai ulang foto sebelumnya dengan gerak kamera lain
            x["tipe"] = "foto"; x["gambar"] = _gambar(terakhir or foto_pertama); x["gerak"] = ["orbit", "mundur", "kanan", "kiri"][i % 4]
        else:               # benar-benar kosong: kartu teks besar
            x["tipe"] = "penutup"; x["teks_besar"] = (a.get("label") or {}).get("atas") or " ".join(a.get("kata_kunci") or [])[:40]
        out.append(x)
    return out, sumber


def sfx(adegan):
    s = []
    for i, a in enumerate(adegan):
        m = a["mulai"]
        if i: s.append({"src": "whoosh.wav", "at": max(0, m - 0.08), "vol": 0.4})
        if a.get("label"):
            for k in range(min(16, len(a["label"].get("atas", "")))): s.append({"src": "ketik.wav", "at": m + 0.33 + k * 0.04, "vol": 0.28})
        if a["tipe"] == "angka":
            for k in range(14): s.append({"src": "tik.wav", "at": m + 0.25 + k * 0.1, "vol": 0.3})
        if a["tipe"] == "peta":
            for k in range(len(a["peta"]["titik"])): s.append({"src": "pop.wav", "at": m + 0.2 + k * 0.33, "vol": 0.45})
        if a["tipe"] == "dokumen": s.append({"src": "spidol.wav", "at": m + (a["selesai"] - m) * 0.35, "vol": 0.5})
        if a["tipe"] in ("potret", "perbandingan"): s.append({"src": "pop.wav", "at": m + 0.35, "vol": 0.5})
        if a.get("guncang") is not None: s.append({"src": "tabrak.wav", "at": m + a["guncang"], "vol": 0.85})
    return s


def konten(job, akun, store, mode="otomatis", teks=None, audio=None, progress=None, cancel=None):
    from bot import akun as AK
    from .. import pipeline as P
    job = os.path.abspath(job)
    niche = AK.niche_akun(akun)
    if not niche: raise RuntimeError("Akun ini belum punya niche. Kunci niche dulu di menu akun.")
    durasi = int(akun.get("durasi", 60))
    try:
        from bot import bersih
        lepas, sisa = bersih.bersihkan()
        if lepas > 0.05: _p(progress, f"🧹 Video lama dibersihkan: {lepas:.1f} GB dilepas")
    except Exception as e: print("bersih:", e)

    wav = os.path.join(job, "suara.wav")
    if mode == "suara":
        S.ke_wav(audio, wav)
        _p(progress, "👂 Mendengarkan suara (Whisper)…")
        spoken, _ = V.kata_audio(store, wav)
        lines = P.kalimat(teks) if teks else S.kalimat_dari_kata(spoken)
        if not lines: raise RuntimeError("Suara tidak bisa ditranskrip. Kirim naskahnya juga (caption atau pesan berikutnya).")
        _p(progress, "✍️ Claude merancang adegan Arsip Sinematik…")
        plan = N.buat(akun, niche, "suara", fixed_lines=lines, durasi=durasi, progress=progress)
        kata = SK.cocokkan(plan["adegan"], spoken or [])
        total = round(S.durasi(wav) + 1.0, 2); faktor = 1.0
    else:
        _p(progress, "✍️ Claude menulis naskah Arsip Sinematik (cek fakta)…")
        plan = N.buat(akun, niche, mode, teks=teks, durasi=durasi, progress=progress)
        _cek(cancel)
        wav, kata = SU.bicara(store, akun["narator"], plan["adegan"], job, progress)
        total, faktor = SK.pas_durasi(wav, kata, plan["adegan"], job, durasi)
    _cek(cancel)
    SK.waktu_adegan(plan["adegan"], total)
    kata_layar = SK.teks_layar(kata, plan["adegan"])
    _p(progress, f"⏱️ Sinkron {len(kata_layar)} kata · {len(plan['adegan'])} adegan · {total:.0f} dtk")

    adegan, sumber_foto = bangun_adegan(plan["adegan"], job, progress)
    _cek(cancel)
    mus = MU.buat(plan.get("suasana_musik", "misteri"), total + 0.5, os.path.join(job, "musik.wav"), seed=int(time.time()) % 1000) if akun.get("musik", True) else None
    plan["foto"] = sumber_foto
    json.dump(plan, open(os.path.join(job, "plan.json"), "w"), ensure_ascii=False, indent=1)

    props = {"fps": 30, "durasi": total, "judul": plan.get("judul"), "narasi": R.url(wav), "musik": R.url(mus) if mus else None,
             "volume_musik": 0.2, "kata": kata_layar, "adegan": adegan, "sfx": sfx(adegan)}
    _p(progress, "🎞️ Render Arsip Sinematik (kamera 3D)…")
    out = R.render(props, job, progress, cancel)
    tg = A.kecilkan(out, os.path.join(job, "video_tg.mp4"))
    for f in os.listdir(job):
        if f.startswith("arsip_peta_") or f in ("musik.wav",): os.remove(os.path.join(job, f))
    AK.catat_video(akun["id"], {"t": int(time.time()), "judul": plan.get("judul"), "topik": plan.get("topik"), "analogi": "",
                                "pola": "arsip-" + str(plan.get("penyampaian", "")), "hook": "arsip", "penjelasan": "arsip", "job": os.path.basename(job)})
    return {"video": out, "telegram": tg, "durasi": total, "plan": plan, "meta": plan.get("meta", {}), "kartu": {"gaya": "arsip-sinematik"}}
