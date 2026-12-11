"""Facebook comment replies without extra Claude calls.
New comments on the account's reels (last HARI days) ride along in the Claude call that writes the next video;
Claude answers them in the same JSON. Replies are posted later with random gaps; complaints/corrections go to Telegram."""
import json, os, random, time
from . import akun as AK

HARI = 3                 # answer comments on reels from the last 3 days
MAKS_PER_VIDEO = 25      # comments per Claude call
MAKS_PER_JAM = 20        # replies per hour per Page


def _file(aid): return os.path.join(AK.dir_akun(aid), "komentar.json")


def _baca(aid):
    try: d = json.load(open(_file(aid)))
    except Exception: d = {}
    for k, v in (("seen", []), ("antri", []), ("lapor", []), ("kirim", [])): d.setdefault(k, v)
    return d


def _tulis(aid, d):
    d["seen"] = d["seen"][-3000:]; d["kirim"] = [t for t in d["kirim"] if time.time() - t < 3600]
    json.dump(d, open(_file(aid), "w"), ensure_ascii=False)


def catat_video(aid, vid):
    def f(x):
        x.setdefault("fb_video", []).append({"vid": str(vid), "t": time.time()}); x["fb_video"] = x["fb_video"][-60:]
    AK.ubah(aid, f)


def aktif(a):
    return a.get("balas_komentar", True) and a.get("platform", {}).get("fb") and AK.meta(a["id"]).ready_fb()


def kumpulkan(a):
    """new comments to answer (blocking, network). [] when off / not logged in / nothing new."""
    if not aktif(a): return []
    m = AK.meta(a["id"]); d = _baca(a["id"]); seen = set(d["seen"]) | {x["id"] for x in d["antri"]}
    try: page_id = m._page()["id"]
    except Exception: return []
    out = []
    for v in reversed(a.get("fb_video", [])):
        if time.time() - v["t"] > HARI * 86400: continue
        try: cs = m.komentar(v["vid"])
        except Exception as e: print("komentar", v["vid"], str(e)[:160]); continue
        for c in cs:
            teks = (c.get("message") or "").strip(); dari = c.get("from") or {}
            if not teks or c["id"] in seen or dari.get("id") == page_id: continue
            out.append({"id": c["id"], "teks": teks[:300], "nama": (dari.get("name") or "")[:40]})
            if len(out) >= MAKS_PER_VIDEO: return out
    return out


def prompt(koms, persona=""):
    if not koms: return ""
    baris = "\n".join(f'- id "{k["id"]}" ({k["nama"] or "penonton"}): {json.dumps(k["teks"], ensure_ascii=False)}' for k in koms)
    return ("\n\n# KOMENTAR PENONTON (balas sekalian, di field \"balasan\" pada JSON yang sama)\n"
            "Balas tiap komentar dengan gaya narator akun ini" + (f" ({persona})" if persona else "") + ". Aturan:\n"
            "- Bahasa sama dengan komentarnya (Inggris dibalas Inggris). 1-2 kalimat, ramah, spesifik ke isi komentarnya, boleh 1 emoji. Tiap balasan beda.\n"
            "- Pertanyaan: jawab singkat kalau kamu yakin faktanya benar; kalau tidak yakin, bilang akan dibahas/ dicek, jangan mengarang.\n"
            "- Jangan minta like/follow/share, jangan kasih link, jangan janji apa pun.\n"
            "- kategori: \"balas\" (normal) | \"lewati\" (spam, promosi, link, kasar, cuma emoji) | \"lapor\" (koreksi fakta, protes, keluhan, topik sensitif — "
            "isi \"balas\" dengan usulan balasan, pemilik akun yang memutuskan).\n"
            "Format: \"balasan\": [{\"id\": \"<id komentar>\", \"kategori\": \"balas|lewati|lapor\", \"balas\": \"...\"}]\n"
            "Komentar:\n" + baris)


def simpan_balasan(aid, koms, balasan):
    if not koms: return 0
    by_id = {k["id"]: k for k in koms}; d = _baca(aid); t = time.time() + random.uniform(120, 600); n = 0
    for b in balasan or []:
        k = by_id.pop(str(b.get("id")), None)
        if not k: continue
        d["seen"].append(k["id"]); teks = (b.get("balas") or "").strip()[:400]; jenis = b.get("kategori", "balas")
        if jenis == "lapor": d["lapor"].append(dict(k, usul=teks))
        elif jenis == "balas" and teks and "http" not in teks.lower():
            d["antri"].append({"id": k["id"], "teks": teks, "due": t, "coba": 0}); t += random.uniform(120, 900); n += 1
    d["seen"] += list(by_id)      # comments Claude did not answer are not offered again
    _tulis(aid, d); return n


def tick():
    """post replies that are due (blocking). Returns Telegram messages for comments that need the owner."""
    pesan = []
    for a in AK.semua():
        if not os.path.exists(_file(a["id"])): continue
        d = _baca(a["id"]); ubah = False
        for k in d["lapor"]:
            pesan.append(f"💬 {a.get('nama') or a['id']}: komentar perlu kamu cek\n“{k['teks']}” — {k.get('nama') or 'penonton'}\n"
                         f"Usulan balasan: {k.get('usul') or '-'}\nhttps://www.facebook.com/{k['id']}")
        if d["lapor"]: d["lapor"] = []; ubah = True
        if aktif(a):
            now = time.time(); sisa = MAKS_PER_JAM - len([x for x in d["kirim"] if now - x < 3600]); m = AK.meta(a["id"])
            for item in sorted(d["antri"], key=lambda x: x["due"]):
                if sisa <= 0 or item["due"] > now: break
                try:
                    m.balas(item["id"], item["teks"]); d["antri"].remove(item); d["kirim"].append(now); sisa -= 1
                except Exception as e:
                    item["coba"] += 1; item["due"] = now + 600; print("balas komentar:", str(e)[:200])
                    if item["coba"] >= 3: d["antri"].remove(item)
                ubah = True
                break                                     # at most one reply per account per minute
        if ubah: _tulis(a["id"], d)
    return pesan
