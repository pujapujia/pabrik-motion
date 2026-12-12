"""Job pipelines.
konten(): niche-locked content for one account.  iklan(): product ad from photos (+ optional recorded voice).
Order is always: script → VOICE FIRST → word timing → style card → render → mix."""
import json, os, re, time, subprocess
import requests
from . import claude as C, gaya as G, selaras as S, suara as V, audio as A
from .motion import render as R
from .keys import KeyPool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _p(progress, txt):
    if progress: progress(txt)


def _cek(cancel):
    if cancel and cancel(): raise RuntimeError("Dibatalkan.")


def kalimat(teks):
    parts = re.split(r"(?<=[.?!…])\s+|\n+", (teks or "").strip())
    return [p.strip() for p in parts if p.strip()]


def _timing(job, lines, spoken, wav):
    if spoken:
        try: return S.cocokkan(lines, spoken), "kata"
        except Exception as e: print("cocokkan:", e)
    return S.dari_jeda(lines, S.jeda(wav)), "jeda"


def _render_dan_gabung(job, plan, words, wav, kartu, progress, cancel, musik=None, sfx=True):
    try:
        from bot import bersih
        lepas, sisa = bersih.bersihkan()
        if lepas > 0.05: _p(progress, f"🧹 Video lama dibersihkan: {lepas:.1f} GB dilepas")
        if sisa < 2: _p(progress, f"⚠️ Disk VPS tinggal {sisa:.1f} GB")
    except Exception as e: print("bersih:", e)
    dur = S.durasi(wav)
    json.dump(plan, open(os.path.join(job, "plan.json"), "w"), ensure_ascii=False, indent=1)
    json.dump({"words": words, "durasi": dur}, open(os.path.join(job, "waktu.json"), "w"))
    json.dump(kartu, open(os.path.join(job, "kartu.json"), "w"))
    _p(progress, "🎨 Gaya: " + G.ringkas(kartu)[:180])
    silent = os.path.join(job, "visual.mp4")
    _, tl = R.render_video(job, silent, progress=progress, cancel=cancel)
    _cek(cancel); _p(progress, "🔊 Menggabungkan suara, musik & efek…")
    out = os.path.join(job, "video.mp4")
    A.gabung(silent, wav, out, tl["sfx"], tl["end"], musik=musik, sfx=sfx)
    os.remove(silent)
    tg = A.kecilkan(out, os.path.join(job, "video_tg.mp4"))
    return out, tg, tl["end"]


def konten(job, akun, store, mode="otomatis", teks=None, audio=None, progress=None, cancel=None):
    job = os.path.abspath(job)
    from bot import akun as AK
    niche = AK.niche_akun(akun)
    if not niche: raise RuntimeError("Akun ini belum punya niche. Kunci niche dulu di menu akun.")
    if akun.get("gaya_video") == "arsip" and akun.get("format") != "sketsa":
        from .arsip import jalan as ARSIP
        return ARSIP.konten(job, akun, store, mode, teks, audio, progress, cancel)
    riw = akun.get("riwayat", {}); durasi = int(akun.get("durasi", 45))
    from bot import komentar as KOM
    try: koms = KOM.kumpulkan(akun)
    except Exception as e: print("komentar:", e); koms = []
    if koms: _p(progress, f"💬 {len(koms)} komentar baru ikut dibalas")
    ek = KOM.prompt(koms, (akun.get("persona") or {}).get("nama", ""))
    kartu = G.buat_kartu(akun["id"], niche.get("mood", []), akun.get("ciri_tetap"))
    var = C.pilih_variasi(riw)
    _p(progress, f"✍️ Claude menulis naskah ({var['pola']['id']} · hook {var['hook']['id']} · {var['penjelasan']['id']})…")
    wav = os.path.join(job, "suara.wav")
    if akun.get("format") == "sketsa":
        res = _sketsa(job, akun, store, niche, var, kartu, mode, teks, durasi, progress, cancel, ek)
        KOM.simpan_balasan(akun["id"], koms, res["plan"].get("balasan")); return res
    if mode == "suara":
        V_src = audio; S.ke_wav(V_src, wav)
        _p(progress, "👂 Mendengarkan suara (Whisper)…")
        spoken, how = V.kata_audio(store, wav)
        lines0 = kalimat(teks) if teks else S.kalimat_dari_kata(spoken)
        if not lines0: raise RuntimeError("Suara tidak bisa ditranskrip. Kirim naskahnya juga (caption atau pesan berikutnya).")
        plan = C.buat_rencana(C.prompt_konten(akun, niche, var, kartu, "suara", fixed_lines=lines0, durasi=durasi) + ek, niche, durasi, fixed_n=len(lines0), progress=progress)
    else:
        plan = C.buat_rencana(C.prompt_konten(akun, niche, var, kartu, mode, teks=teks, durasi=durasi) + ek, niche, durasi, progress=progress)
        _cek(cancel); _p(progress, "🎙️ Membuat suara narator…")
        ucap = " ".join(l["ucap"] for l in plan["lines"])
        mp3 = os.path.join(job, "suara.mp3")
        spoken = V.bicara(store, akun["narator"], ucap, mp3)
        S.ke_wav(mp3, wav)
        if not spoken: spoken, _ = V.kata_audio(store, wav)
    _cek(cancel)
    n_bls = KOM.simpan_balasan(akun["id"], koms, plan.get("balasan"))
    if n_bls: _p(progress, f"💬 {n_bls} balasan komentar dijadwalkan")
    lines = [l["text"] for l in plan["lines"]]
    words, how = _timing(job, lines, spoken, wav)
    _p(progress, f"⏱️ Sinkron {len(words)} kata ({how})")
    musik = A.pilih_musik() if akun.get("musik", True) else None
    out, tg, dur = _render_dan_gabung(job, plan, words, wav, kartu, progress, cancel, musik=musik)
    G.simpan_kartu(akun["id"], kartu, plan.get("judul", ""))
    rec = {"t": int(time.time()), "judul": plan.get("judul"), "topik": plan.get("topik"), "analogi": plan.get("analogi"),
           "pola": var["pola"]["id"], "hook": var["hook"]["id"], "penjelasan": var["penjelasan"]["id"], "job": os.path.basename(job)}
    AK.catat_video(akun["id"], rec)
    return {"video": out, "telegram": tg, "durasi": dur, "plan": plan, "meta": plan.get("meta", {}), "kartu": kartu}


def _sketsa(job, akun, store, niche, var, kartu, mode, teks, durasi, progress, cancel, ek=""):
    from bot import akun as AK
    cast = {pm["id"]: pm for pm in akun.get("pemeran", [])}
    if len(cast) < 2: raise RuntimeError("Format sketsa butuh minimal 2 pemeran (menu akun → 🐔 Pemeran).")
    plan = C.buat_rencana(C.prompt_sketsa(akun, niche, var, kartu, mode, teks, durasi) + ek, niche, durasi, progress=progress, pemeran=cast)
    for ln in plan["lines"]:
        if ln.get("speaker") not in cast and ln.get("speaker") != "narator": ln["speaker"] = list(cast)[0]
    plan["pemeran"] = {k: {"nama": v["nama"], "warna": v.get("warna", "putih"), "aksesori": v.get("aksesori", "")} for k, v in cast.items()}
    _cek(cancel); _p(progress, "🎙️ Rekam suara tiap pemeran…")
    wav = os.path.join(job, "suara.wav")
    spoken = V.bicara_dialog(store, plan["lines"], cast, akun.get("narator"), wav)
    words, how = _timing(job, [l["text"] for l in plan["lines"]], spoken, wav)
    musik = A.pilih_musik() if akun.get("musik", True) else None
    out, tg, dur = _render_dan_gabung(job, plan, words, wav, kartu, progress, cancel, musik=musik)
    G.simpan_kartu(akun["id"], kartu, plan.get("judul", ""))
    AK.catat_video(akun["id"], {"t": int(time.time()), "judul": plan.get("judul"), "topik": plan.get("topik"), "analogi": "",
                                 "pola": "sketsa", "hook": var["hook"]["id"], "penjelasan": "sketsa", "job": os.path.basename(job)})
    return {"video": out, "telegram": tg, "durasi": dur, "plan": plan, "meta": plan.get("meta", {}), "kartu": kartu}


# ---------------------------------------------------------------- ads
def _hapus_bg(store, src, dst):
    """Product cut-out with fal (BiRefNet). Optional: skipped if no fal key or it fails."""
    def f(k):
        import fal_client
        os.environ["FAL_KEY"] = k
        url = fal_client.upload_file(src)
        r = requests.post("https://fal.run/fal-ai/birefnet", headers={"Authorization": f"Key {k}", "Content-Type": "application/json"},
                          json={"image_url": url, "output_format": "png"}, timeout=180)
        from .keys import cek_error
        if r.status_code != 200: cek_error(r, "fal")
        return requests.get(r.json()["image"]["url"], timeout=120).content
    try:
        open(dst, "wb").write(KeyPool(store, "fal").call(f)); return True
    except Exception as e:
        print("hapus bg:", e); return False


def iklan(job, store, fotos, info="", audio=None, narator=None, potong_bg=True, durasi=35, progress=None, cancel=None):
    job = os.path.abspath(job)
    from PIL import Image
    paths = []
    for i, f in enumerate(fotos[:6], 1):
        p = os.path.join(job, f"foto{i}.png")
        im = Image.open(f).convert("RGB"); im.thumbnail((1600, 1600)); im.save(p)
        paths.append(p)
        if potong_bg and KeyPool(store, "fal").keys():
            _p(progress, f"✂️ Memotong latar foto {i}…"); _hapus_bg(store, p, os.path.join(job, f"foto{i}_nobg.png"))
    kartu = G.buat_kartu("iklan", ["bisnis", "keseharian", "hiburan"])
    wav = os.path.join(job, "suara.wav")
    if audio:
        S.ke_wav(audio, wav); _p(progress, "👂 Mendengarkan suara iklan…")
        spoken, _ = V.kata_audio(store, wav)
        lines0 = S.kalimat_dari_kata(spoken)
        if not lines0: raise RuntimeError("Suara iklan tidak bisa ditranskrip.")
        _p(progress, "✍️ Claude menyusun adegan iklan…")
        plan = C.buat_rencana(C.prompt_iklan(info, paths, lines0, kartu=kartu), None, durasi, fixed_n=len(lines0), progress=progress)
    else:
        _p(progress, "✍️ Claude menulis naskah iklan…")
        plan = C.buat_rencana(C.prompt_iklan(info, paths, durasi=durasi, kartu=kartu), None, durasi, progress=progress)
        _p(progress, "🎙️ Membuat suara iklan…")
        mp3 = os.path.join(job, "suara.mp3")
        spoken = V.bicara(store, narator, " ".join(l["ucap"] for l in plan["lines"]), mp3); S.ke_wav(mp3, wav)
    lines = [l["text"] for l in plan["lines"]]
    words, how = _timing(job, lines, spoken, wav)
    out, tg, dur = _render_dan_gabung(job, plan, words, wav, kartu, progress, cancel, musik=A.pilih_musik())
    G.simpan_kartu("iklan", kartu, plan.get("judul", ""))
    return {"video": out, "telegram": tg, "durasi": dur, "plan": plan, "meta": plan.get("meta", {}), "kartu": kartu}
