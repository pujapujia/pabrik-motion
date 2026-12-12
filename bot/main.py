"""Telegram bot: accounts (one per email/person), niche lock, voice + narrator lock, platform logins with each account's own keys,
schedule, content queue, ads, settings, update.  Run: python -m bot.main   (env: TELEGRAM_TOKEN, OWNER_ID)"""
import asyncio, datetime as dt, json, logging, os, shutil, subprocess, sys, time, traceback, uuid
from zoneinfo import ZoneInfo
from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup as KB
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from bot.store import Store
from bot import akun as AK, upload as UP, komentar as KOM
from engine import suara as V, gaya as G
from engine.keys import KeyPool

DATA = os.path.join(ROOT, "data"); JOBS = os.path.join(DATA, "jobs"); TMP = os.path.join(DATA, "tmp"); MUSIK = os.path.join(DATA, "musik")
for d in (JOBS, TMP, MUSIK): os.makedirs(d, exist_ok=True)
store = Store(os.path.join(DATA, "settings.json"), {"keys": {"elevenlabs": [], "fal": []}, "parked": {}, "potong_bg": True})
OWNER = int(os.environ.get("OWNER_ID", "0") or 0)
TZ = ZoneInfo(os.environ.get("ZONA_WAKTU", "Asia/Makassar"))
LEAD_MENIT = int(os.environ.get("BUAT_SEBELUM_MENIT", "100"))
MAX_MB = int(os.environ.get("MAX_FILE_MB", "20"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"); log = logging.getLogger("bot")
QUEUE: asyncio.Queue = None
CUR = {"job": None, "cancel": False}
PL = {"yt": "▶️ YT", "fb": "📘 FB", "ig": "📸 IG", "th": "🧵 Threads"}


def owner(fn):
    async def w(update: Update, ctx):
        uid = update.effective_user.id if update.effective_user else 0
        if OWNER and uid != OWNER:
            if update.effective_message: await update.effective_message.reply_text("Bot ini privat.")
            return
        return await fn(update, ctx)
    return w


def esc(s): return str(s).replace("_", "\\_").replace("*", "\\*").replace("`", "\\`").replace("[", "\\[")


# Telegram menolak pesan Markdown yang formatnya "rusak" (mis. ada _ atau * dari judul/deskripsi buatan AI).
# Penangkal global: kalau ditolak karena format, kirim ulang pesan yang sama sebagai teks biasa.
def _pasang_penangkal_format():
    from telegram.error import BadRequest
    from telegram.ext import ExtBot
    asli = ExtBot._send_message
    if getattr(asli, "_aman", False): return

    async def aman(self, endpoint, data, *args, **kw):
        try:
            return await asli(self, endpoint, data, *args, **kw)
        except BadRequest as e:
            if "parse entities" not in str(e).lower() and "can't find end" not in str(e).lower(): raise
            log.warning("format Markdown ditolak Telegram, kirim ulang sebagai teks biasa: %s", e)
            kw["parse_mode"] = None; data.pop("parse_mode", None)
            return await asli(self, endpoint, data, *args, **kw)
    aman._aman = True
    ExtBot._send_message = aman


_pasang_penangkal_format()


def mask(k): return k[:4] + "…" + k[-4:] if len(k) > 10 else "…"
def nm(a): return a.get("nama") or a["id"]


async def edit(q, text, kb=None, **kw):
    try: return await q.edit_message_text(text, reply_markup=kb, disable_web_page_preview=True, **kw)
    except Exception:
        return await q.message.reply_text(text, reply_markup=kb, disable_web_page_preview=True, **kw)


# ================================================================ menus
def menu_utama():
    n = len(AK.semua())
    return KB([[B("🎬 Buat video", callback_data="bv"), B("🛒 Buat iklan", callback_data="ik:mulai")],
               [B(f"👤 Akun ({n})", callback_data="ak"), B("➕ Tambah akun", callback_data="ak:baru")],
               [B("📋 Antrian & jadwal", callback_data="st"), B("⚙️ Pengaturan", callback_data="set")]])


def menu_akun_list(prefix="a:"):
    rows = []
    for a in AK.semua():
        n = AK.niche_akun(a); kurang = AK.siap(a)
        rows.append([B(("✅ " if not kurang else "⚠️ ") + nm(a)[:28] + (f" · {n['nama'][:22]}" if n else ""), callback_data=prefix + a["id"])])
    rows.append([B("➕ Tambah akun", callback_data="ak:baru"), B("⬅️ Menu", callback_data="home")])
    return KB(rows)


def teks_akun(a):
    n = AK.niche_akun(a); st = AK.status_platform(a["id"]); on = a.get("platform", {})
    nar = a.get("narator") or {}
    lines = [f"👤 *{esc(nm(a))}*",
             f"🎯 Niche: {esc(n['nama']) + ' 🔒' if n else '— belum dikunci'}",
             f"🎙️ Suara: {esc(nar.get('voice_name', '—'))} ({nar.get('provider', '-')}, {nar.get('preset', '-')})" if nar else "🎙️ Suara: —",
             f"🗣️ Gaya narator: {esc((a.get('persona') or {}).get('nama', '—'))}",
             f"🎨 Gaya video: {'Arsip Sinematik' if a.get('gaya_video') == 'arsip' else 'Motion 2D'}" + (" (tidak dipakai di Sketsa)" if a.get('format') == 'sketsa' and a.get('gaya_video') == 'arsip' else ""),
             f"🎭 Format: {'Sketsa komedi ayam' if a.get('format') == 'sketsa' else 'Narasi'}"
             + (f" · 🐔 {', '.join(esc(p['nama']) for p in a.get('pemeran', [])) or 'belum ada pemeran'}" if a.get('format') == 'sketsa' else ""),
             f"⏱️ Durasi {a.get('durasi', 45)} dtk · 🎵 Musik {'ON' if a.get('musik', True) else 'OFF'} · 💬 Balas komentar {'ON' if a.get('balas_komentar', True) else 'OFF'}",
             f"⏰ Jadwal: {', '.join(a.get('jadwal') or []) or '—'} · Otomatis {'ON' if a.get('auto') else 'OFF'}",
             "", "Platform (login & aktif):"]
    for k, lab in PL.items():
        lines.append(f"{'🟢' if on.get(k) else '⚪'} {lab}: {esc(st.get(k) or 'belum login')}")
    kurang = AK.siap(a)
    if kurang: lines += ["", "⚠️ Belum lengkap: " + ", ".join(kurang)]
    return "\n".join(lines)


def kb_akun(a):
    aid = a["id"]; on = a.get("platform", {})
    return KB([
        [B("🎯 Niche", callback_data=f"n:{aid}"), B("🎙️ Suara", callback_data=f"v:{aid}"), B("🗣️ Gaya narator", callback_data=f"p:{aid}")],
        [B("▶️ YouTube", callback_data=f"y:{aid}"), B("📘📸 FB + IG", callback_data=f"m:{aid}"), B("🧵 Threads", callback_data=f"t:{aid}")],
        [B(f"{'🟢' if on.get(k) else '⚪'} {lab}", callback_data=f"pl:{aid}:{k}") for k, lab in PL.items()],
        [B("⏰ Jadwal", callback_data=f"j:{aid}"), B(f"⏱️ {a.get('durasi', 45)} dtk", callback_data=f"du:{aid}"),
         B(f"🎵 {'ON' if a.get('musik', True) else 'OFF'}", callback_data=f"mu:{aid}")],
        [B(f"🎨 {'Arsip Sinematik' if a.get('gaya_video') == 'arsip' else 'Motion 2D'}", callback_data=f"gv:{aid}")],
        [B(f"🎭 {'Sketsa ayam' if a.get('format') == 'sketsa' else 'Narasi'}", callback_data=f"fmt:{aid}"),
         B(f"🐔 Pemeran ({len(a.get('pemeran', []))})", callback_data=f"pm:{aid}")],
        [B(f"💬 Balas komentar {'ON' if a.get('balas_komentar', True) else 'OFF'}", callback_data=f"bk:{aid}"), B("📌 Ciri tetap", callback_data=f"ct:{aid}")],
        [B("🎬 Buat video", callback_data=f"bv:{aid}")],
        [B("🗑️ Hapus akun", callback_data=f"del:{aid}"), B("⬅️ Akun", callback_data="ak")]])


def menu_set():
    st = store.get(); k = st["keys"]
    return KB([[B(f"🔑 ElevenLabs ({len(k['elevenlabs'])})", callback_data="k:elevenlabs"), B(f"🔑 fal ({len(k['fal'])})", callback_data="k:fal")],
               [B(f"🎵 Musik latar ({len([f for f in os.listdir(MUSIK)])})", callback_data="musik")],
               [B(f"✂️ Potong latar foto iklan (fal): {'ON' if st.get('potong_bg', True) else 'OFF'}", callback_data="pbg")],
               [B("🔄 Update dari GitHub", callback_data="upd"), B("⬅️ Menu", callback_data="home")]])


def kb_keys(prov):
    st = store.get(); now = time.time(); rows = []
    for i, k in enumerate(st["keys"][prov]):
        stat = "⏸️" if st.get("parked", {}).get(k[-8:], 0) > now else "✅"
        rows.append([B(f"{stat} {mask(k)}", callback_data="noop"), B("🗑️", callback_data=f"kd:{prov}:{i}")])
    rows += [[B("➕ Tambah key", callback_data=f"ka:{prov}"), B("♻️ Aktifkan ulang", callback_data=f"kr:{prov}")], [B("⬅️ Pengaturan", callback_data="set")]]
    return KB(rows)


# ================================================================ /kirim <id> — kirim ulang video yang sudah jadi
@owner
async def kirim_ulang(update: Update, ctx):
    args = ctx.args or []
    if not args:
        siap = []
        for jid in sorted(os.listdir(JOBS), reverse=True)[:40]:
            j = baca_job(jid)
            if j and j.get("video") and os.path.exists(j["video"]): siap.append(jid)
        teks = "Video yang masih ada di VPS:\n" + "\n".join(f"/kirim {x}" for x in siap[:15]) if siap else "Belum ada video yang tersimpan."
        return await update.message.reply_text(teks)
    jid = os.path.basename(args[0]); j = baca_job(jid)
    if not j: return await update.message.reply_text("ID tidak ditemukan.")
    d = os.path.join(JOBS, jid)
    tg = j.get("telegram") or os.path.join(d, "video_tg.mp4")
    vid = tg if os.path.exists(tg) else j.get("video")
    if not vid or not os.path.exists(vid):
        cands = [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".mp4")] if os.path.isdir(d) else []
        vid = min(cands, key=os.path.getsize) if cands else None
    if not vid: return await update.message.reply_text("File videonya sudah tidak ada di VPS.")
    if not j.get("video"):
        j["video"] = max([os.path.join(d, f) for f in os.listdir(d) if f.endswith(".mp4")], key=os.path.getsize)
    if j.get("status") == "gagal": j["status"] = "siap"
    if j.get("upload_at") and j["upload_at"] < time.time(): j["auto_dicoba"] = True   # jadwal sudah lewat: jangan upload diam-diam
    tulis_job(j)
    meta = j.get("meta") or {}
    plats, rm = [], None
    if j.get("akun"):
        a = AK.baca(j["akun"])
        if a: plats = UP.aktif(a); rm = kb_hasil(jid, {}, plats)
    cap = f"🎬 {meta.get('yt_judul') or j.get('judul') or jid}\n\n{(meta.get('yt_deskripsi') or meta.get('ig_caption') or '')[:700]}"
    with open(vid, "rb") as fh:
        await update.message.reply_video(fh, caption=cap[:1000], supports_streaming=True, reply_markup=rm, read_timeout=600, write_timeout=600)


# ================================================================ /start
@owner
async def start(update: Update, ctx):
    ctx.user_data.clear()
    await update.message.reply_text("🎬 *Pabrik Motion*\nVideo motion 2D per akun: niche terkunci, gaya selalu beda, upload ke YT/FB/IG/Threads.",
                                    parse_mode="Markdown", reply_markup=menu_utama())


# ================================================================ buttons
@owner
async def tombol(update: Update, ctx):
    q = update.callback_query; d = q.data; await q.answer()
    ud = ctx.user_data
    try:
        return await _tombol(q, d, ud, ctx)
    except Exception as e:
        log.error(traceback.format_exc()); await q.message.reply_text(f"❌ {str(e)[:500]}")


async def _tombol(q, d, ud, ctx):
    if d == "noop": return
    if d == "home": ud.clear(); return await edit(q, "🎬 Menu utama", menu_utama())
    if d == "ak": return await edit(q, "👤 Pilih akun:", menu_akun_list())
    if d == "ak:baru":
        ud["await"] = "akun_baru"
        return await edit(q, "➕ Kirim nama akun (biasanya emailnya, mis. `temen@gmail.com`).", parse_mode="Markdown")
    if d.startswith("a:"):
        a = AK.baca(d[2:]); return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    # ---------- niche
    if d.startswith("n:"):
        aid = d[2:]; a = AK.baca(aid)
        if a.get("niche_id"):
            return await edit(q, f"🎯 Niche akun ini terkunci: *{AK.niche_akun(a)['nama']}*.\nSemua video akun ini tetap di niche ini.",
                              KB([[B("🔓 Lepas niche (hati-hati)", callback_data=f"nl:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]), parse_mode="Markdown")
        rows = [[B(k, callback_data=f"nk:{aid}:{i}")] for i, k in enumerate(AK.kategori())]
        rows += [[B("✍️ Ketik niche sendiri", callback_data=f"nc:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]
        return await edit(q, "🎯 Pilih kategori niche (niche yang sudah dipakai akun lain tampil 🔒):", KB(rows))
    if d.startswith("nk:"):
        _, aid, i = d.split(":"); kat = AK.kategori()[int(i)]; lock = AK.niche_terkunci(); rows = []
        for ix, n in enumerate(AK.NICHE):
            if n["kategori"] != kat: continue
            if n["id"] in lock: rows.append([B(f"🔒 {n['nama']} · {nm(AK.baca(lock[n['id']]))[:16]}", callback_data="noop")])
            else: rows.append([B(n["nama"], callback_data=f"np:{aid}:{ix}")])
        rows.append([B("⬅️ Kategori", callback_data=f"n:{aid}")])
        return await edit(q, f"🎯 {kat}", KB(rows))
    if d.startswith("np:"):
        _, aid, ix = d.split(":", 2); n = AK.NICHE[int(ix)]
        return await edit(q, f"Kunci niche *{esc(n['nama'])}* untuk akun ini?\nSetelah dikunci, niche ini tidak bisa dipilih akun lain dan semua video akun ini tetap di niche ini.",
                          KB([[B("🔒 Ya, kunci", callback_data=f"nok:{aid}:{ix}")], [B("⬅️ Batal", callback_data=f"n:{aid}")]]), parse_mode="Markdown")
    if d.startswith("nok:"):
        _, aid, ix = d.split(":", 2); AK.kunci_niche(aid, AK.NICHE[int(ix)]["id"]); a = AK.baca(aid)
        return await edit(q, "✅ Niche dikunci.\n\n" + teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("nc:"):
        ud["await"] = "niche_custom:" + d[3:]
        return await edit(q, "✍️ Ketik niche untuk akun ini (spesifik lebih bagus, mis. `sejarah kopi nusantara`).", parse_mode="Markdown")
    if d.startswith("nl:"):
        aid = d[3:]
        return await edit(q, "Yakin lepas niche? Riwayat video tetap tersimpan; niche jadi bisa dipilih akun lain.",
                          KB([[B("🔓 Ya, lepas", callback_data=f"nlok:{aid}")], [B("⬅️ Batal", callback_data=f"a:{aid}")]]))
    if d.startswith("nlok:"):
        AK.lepas_niche(d[5:]); a = AK.baca(d[5:]); return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    # ---------- voice
    if d.startswith("v:"):
        aid = d[2:]; ud.pop("voice_for", None)
        return await edit(q, "🎙️ Suara narator akun ini (dikunci: sama di setiap video). Sumber suara:",
                          KB([[B("ElevenLabs", callback_data=f"vp:{aid}:elevenlabs:0"), B("fal", callback_data=f"vp:{aid}:fal:0")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]))
    if d.startswith("vp:"):
        _, aid, prov, page = d.split(":"); page = int(page)
        if "voices" not in ud or ud.get("voices_prov") != prov:
            ud["voices"] = await asyncio.to_thread(V.daftar_suara, store, prov); ud["voices_prov"] = prov
        vs = ud["voices"]; rows = []
        for i, v in enumerate(vs[page * 8:(page + 1) * 8], page * 8):
            rows.append([B(f"{v['name']} · {v['gender']} {v['age']}".strip(" ·")[:40], callback_data=f"vs:{aid}:{i}")])
        nav = []
        if page: nav.append(B("◀️", callback_data=f"vp:{aid}:{prov}:{page - 1}"))
        if (page + 1) * 8 < len(vs): nav.append(B("▶️", callback_data=f"vp:{aid}:{prov}:{page + 1}"))
        if nav: rows.append(nav)
        rows.append([B("⬅️", callback_data=f"v:{aid}")])
        return await edit(q, f"🎙️ Pilih suara ({prov}):", KB(rows))
    if d.startswith("vs:"):
        _, aid, i = d.split(":"); v = ud["voices"][int(i)]; ud["voice_pick"] = {"provider": ud["voices_prov"], "voice_id": v["id"], "voice_name": v["name"]}
        rows = [[B(k.capitalize(), callback_data=f"vset:{aid}:{k}")] for k in V.PRESET]
        return await edit(q, f"🎙️ {v['name']} — pilih intonasi (dikunci):\n• stabil: rata & jelas\n• ekspresif: naik-turun\n• santai: ngobrol\n• tenang: pelan\n• semangat: cepat & bertenaga", KB(rows))
    if d.startswith("vset:"):
        _, aid, pre = d.split(":"); nar = dict(ud.get("voice_pick") or {}); nar.update(preset=pre, settings=dict(V.DEFAULT_SETTINGS, **V.PRESET[pre]))
        vf = ud.pop("voice_for", None)
        if vf is not None:
            AK.ubah(aid, lambda x: x["pemeran"][vf].__setitem__("voice", nar))
            await edit(q, f"✅ Suara {AK.baca(aid)['pemeran'][vf]['nama']}: {nar['voice_name']} ({pre}). Membuat contoh…")
            try:
                p = os.path.join(TMP, f"contoh_{aid}_{vf}.mp3"); await asyncio.to_thread(V.contoh, store, nar, p, "Halo, gue pemeran baru di sini. Suara gue begini nih.")
                with open(p, "rb") as fh: await q.message.reply_audio(fh, title="Contoh suara pemeran")
            except Exception as e: await q.message.reply_text(f"(contoh suara gagal: {str(e)[:200]})")
            return await _tombol_msg(q.message, ud, f"pm:{aid}", ctx)
        AK.ubah(aid, lambda x: x.__setitem__("narator", nar))
        await edit(q, f"✅ Suara dikunci: {nar['voice_name']} ({pre}). Membuat contoh suara…")
        try:
            p = os.path.join(TMP, f"contoh_{aid}.mp3"); await asyncio.to_thread(V.contoh, store, nar, p)
            with open(p, "rb") as fh: await q.message.reply_audio(fh, title=f"Contoh {nar['voice_name']}")
        except Exception as e: await q.message.reply_text(f"(contoh suara gagal: {str(e)[:200]})")
        a = AK.baca(aid); return await q.message.reply_text(teks_akun(a), reply_markup=kb_akun(a), parse_mode="Markdown")
    # ---------- gaya video (Motion 2D / Arsip Sinematik)
    if d.startswith("gv:"):
        aid = d[3:]
        def ganti(x):
            x["gaya_video"] = "motion" if x.get("gaya_video") == "arsip" else "arsip"
            if x["gaya_video"] == "arsip": x["durasi"] = 60
        AK.ubah(aid, ganti); a = AK.baca(aid)
        extra = ("\n\n🎞️ Arsip Sinematik: foto & arsip asli + peta + kamera 3D, narator berganti emosi per adegan. Durasi diset 60 dtk."
                 if a.get("gaya_video") == "arsip" else "")
        return await edit(q, teks_akun(a) + extra, kb_akun(a), parse_mode="Markdown")
    # ---------- format & cast (sketch comedy with chickens)
    if d.startswith("fmt:"):
        aid = d[4:]; AK.ubah(aid, lambda x: x.__setitem__("format", "narasi" if x.get("format") == "sketsa" else "sketsa")); a = AK.baca(aid)
        extra = "\n\n🐔 Sketsa: tambahkan minimal 2 pemeran ayam, masing-masing dengan suaranya sendiri." if a.get("format") == "sketsa" else ""
        return await edit(q, teks_akun(a) + extra, kb_akun(a), parse_mode="Markdown")
    if d.startswith("pm:"):
        aid = d[3:]; a = AK.baca(aid)
        rows = [[B(f"🐔 {p['nama']} · {p['warna']}{' · ' + p['aksesori'] if p.get('aksesori') else ''} · {'🎙️ ' + p['voice']['voice_name'] if p.get('voice') else '⚠️ belum ada suara'}"[:60],
                   callback_data=f"pmi:{aid}:{i}")] for i, p in enumerate(a.get("pemeran", []))]
        rows += [[B("➕ Tambah pemeran", callback_data=f"pmb:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]
        return await edit(q, "🐔 Pemeran tetap akun ini (sama di setiap episode; tiap ayam punya suara sendiri):", KB(rows))
    if d.startswith("pmb:"):
        ud["await"] = "pemeran_baru:" + d[4:]
        return await edit(q, "🐔 Kirim nama dan sifat pemeran, format `Nama - sifat`.\nContoh: `Jago - sok tahu, suka pamer gadget baru`", parse_mode="Markdown")
    if d.startswith("pmi:"):
        _, aid, i = d.split(":"); i = int(i); p = AK.baca(aid)["pemeran"][i]
        await kirim_preview_ayam(q.message, p)
        return await q.message.reply_text(f"🐔 *{esc(p['nama'])}*\nSifat: {esc(p.get('sifat') or '-')}\nTampilan: {p['warna']} {p.get('aksesori') or ''}\nSuara: {esc(p['voice']['voice_name']) if p.get('voice') else '—'}",
                                          parse_mode="Markdown", reply_markup=KB([[B("🎙️ Pilih suara", callback_data=f"pmv:{aid}:{i}"), B("🎲 Ganti tampilan", callback_data=f"pmg:{aid}:{i}")],
                                                                                 [B("🗑️ Hapus pemeran", callback_data=f"pmd:{aid}:{i}"), B("⬅️ Pemeran", callback_data=f"pm:{aid}")]]))
    if d.startswith("pmv:"):
        _, aid, i = d.split(":"); ud["voice_for"] = int(i)
        return await edit(q, "🎙️ Suara pemeran ini. Sumber:", KB([[B("ElevenLabs", callback_data=f"vp:{aid}:elevenlabs:0"), B("fal", callback_data=f"vp:{aid}:fal:0")]]))
    if d.startswith("pmg:"):
        _, aid, i = d.split(":"); AK.ganti_tampilan(aid, int(i)); return await _tombol(q, f"pmi:{aid}:{i}", ud, ctx)
    if d.startswith("pmd:"):
        _, aid, i = d.split(":"); AK.ubah(aid, lambda x: x["pemeran"].pop(int(i))); return await _tombol(q, f"pm:{aid}", ud, ctx)
    # ---------- persona
    if d.startswith("p:"):
        aid = d[2:]; rows = [[B(p["nama"], callback_data=f"pp:{aid}:{p['id']}")] for p in AK.PERSONA]
        rows += [[B("✍️ Tulis sendiri", callback_data=f"pc:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]
        return await edit(q, "🗣️ Gaya narator (cara bicara, dikunci per akun):\n\n" + "\n".join(f"• *{p['nama']}*: {p['teks']}" for p in AK.PERSONA)[:3500], KB(rows), parse_mode="Markdown")
    if d.startswith("pp:"):
        _, aid, pid = d.split(":", 2); p = next(x for x in AK.PERSONA if x["id"] == pid)
        AK.ubah(aid, lambda x: x.__setitem__("persona", p)); a = AK.baca(aid)
        return await edit(q, "✅ Gaya narator dikunci.\n\n" + teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("pc:"):
        ud["await"] = "persona:" + d[3:]
        return await edit(q, "✍️ Tulis cara bicara narator, mis. `santai kayak abang-abangan Jakarta, suka bercanda, selalu kasih contoh nyata`.", parse_mode="Markdown")
    # ---------- platform toggles & settings
    if d.startswith("pl:"):
        _, aid, k = d.split(":"); AK.ubah(aid, lambda x: x["platform"].__setitem__(k, not x["platform"].get(k)))
        a = AK.baca(aid); return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("du:"):
        aid = d[3:]; opts = [30, 45, 60, 75, 90]
        AK.ubah(aid, lambda x: x.__setitem__("durasi", opts[(opts.index(x.get("durasi", 45)) + 1) % len(opts)] if x.get("durasi", 45) in opts else 45))
        a = AK.baca(aid); return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("bk:"):
        aid = d[3:]; AK.ubah(aid, lambda x: x.__setitem__("balas_komentar", not x.get("balas_komentar", True))); a = AK.baca(aid)
        return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("mu:"):
        aid = d[3:]; AK.ubah(aid, lambda x: x.__setitem__("musik", not x.get("musik", True))); a = AK.baca(aid)
        return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("ct:"):
        aid = d[3:]; a = AK.baca(aid); cur = (a.get("ciri_tetap") or {}).get("subtitle")
        rows = [[B(("✅ " if cur == o["id"] else "") + o["id"], callback_data=f"cts:{aid}:{o['id']}")] for o in G.CFG["subtitle"]]
        rows += [[B(("✅ " if not cur else "") + "Tidak ada (semua berubah)", callback_data=f"cts:{aid}:-")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]
        return await edit(q, "📌 Ciri tetap: satu gaya subtitle yang selalu sama di akun ini supaya penonton mengenali akunnya. Sumbu lain tetap berubah tiap video.", KB(rows))
    if d.startswith("cts:"):
        _, aid, v = d.split(":"); AK.ubah(aid, lambda x: x.__setitem__("ciri_tetap", {} if v == "-" else {"subtitle": v}))
        a = AK.baca(aid); return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("j:"):
        aid = d[2:]; a = AK.baca(aid); ud["await"] = "jadwal:" + aid
        return await edit(q, f"⏰ Jadwal upload akun ini: {', '.join(a.get('jadwal') or []) or '—'}\nOtomatis: {'ON' if a.get('auto') else 'OFF'}\n\n"
                             f"Kirim jam upload dipisah spasi (zona {TZ.key}), mis. `08:00 12:00 17:00 20:00` = 4 video/hari.\n"
                             f"Video dibuat ±{LEAD_MENIT} menit sebelum jam upload. Ketik `hapus` untuk mengosongkan.",
                          KB([[B(f"Otomatis: {'ON ✅' if a.get('auto') else 'OFF'}", callback_data=f"ja:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]), parse_mode="Markdown")
    if d.startswith("ja:"):
        aid = d[3:]; a = AK.baca(aid)
        if not a.get("auto") and AK.siap(a):
            return await edit(q, "⚠️ Lengkapi dulu: " + ", ".join(AK.siap(a)), KB([[B("⬅️ Akun", callback_data=f"a:{aid}")]]))
        AK.ubah(aid, lambda x: x.__setitem__("auto", not x.get("auto"))); ud.pop("await", None); a = AK.baca(aid)
        return await edit(q, teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("del:"):
        aid = d[4:]
        return await edit(q, f"Hapus akun *{nm(AK.baca(aid))}* beserta key & loginnya? Niche-nya jadi bebas lagi.",
                          KB([[B("🗑️ Ya, hapus", callback_data=f"delok:{aid}")], [B("⬅️ Batal", callback_data=f"a:{aid}")]]), parse_mode="Markdown")
    if d.startswith("delok:"):
        AK.hapus(d[6:]); return await edit(q, "🗑️ Akun dihapus.", menu_akun_list())
    # ---------- YouTube
    if d.startswith("y:"):
        aid = d[2:]; y = AK.yt(aid)
        ch = await asyncio.to_thread(lambda: y.channel() if y.creds() else None) if y.has_client() else None
        return await edit(q, f"▶️ YouTube akun ini: {ch or 'belum login'}\nPakai OAuth client (Desktop app) dari Google Cloud milik akun ini.",
                          KB([[B("🔐 Login / ganti", callback_data=f"yl:{aid}")], [B("♻️ Reset key & login", callback_data=f"yr:{aid}")],
                              [B(f"🔒 Privasi: {AK.baca(aid).get('yt_privacy', 'public')}", callback_data=f"ypv:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]))
    if d.startswith("yl:"):
        aid = d[3:]; y = AK.yt(aid)
        if not y.has_client():
            ud["await"] = "yt_client:" + aid
            return await edit(q, "Kirim *Client ID* dan *Client Secret* YouTube (yang sama dengan bot lain), dipisah spasi:\n"
                                 "`CLIENT_ID CLIENT_SECRET`\nPesan langsung dihapus. (Boleh juga kirim file client\\_secret.json.)", parse_mode="Markdown")
        url = y.auth_url(); ud["await"] = "yt_code:" + aid
        return await edit(q, f"1) Buka link ini dengan akun Google channel tujuan & izinkan:\n{url}\n\n2) Browser membuka halaman *localhost* yang gagal dimuat (normal). Salin SELURUH alamatnya lalu kirim ke sini.", parse_mode="Markdown")
    if d.startswith("yr:"):
        AK.yt(d[3:]).reset(); a = AK.baca(d[3:]); return await edit(q, "♻️ YouTube direset.\n\n" + teks_akun(a), kb_akun(a), parse_mode="Markdown")
    if d.startswith("ypv:"):
        aid = d[4:]; o = ["public", "unlisted", "private"]
        AK.ubah(aid, lambda x: x.__setitem__("yt_privacy", o[(o.index(x.get("yt_privacy", "public")) + 1) % 3]))
        return await _tombol(q, "y:" + aid, ud, ctx)
    # ---------- Meta
    if d.startswith("m:"):
        aid = d[2:]; m = AK.meta(aid); pages = m.data().get("pages", [])
        rows = [[B(("✅ " if p["id"] == m.data().get("page_id") else "") + p["name"][:30] + (" + IG" if p.get("ig") else ""), callback_data=f"mp:{aid}:{p['id']}")] for p in pages]
        rows += [[B("⚡ FB + IG + Threads sekaligus", callback_data=f"ms:{aid}")],
                 [B("🔐 Login Meta (FB+IG)", callback_data=f"ml:{aid}"), B("🔄 Muat ulang Page", callback_data=f"mr:{aid}")],
                 [B("♻️ Reset key & login", callback_data=f"mx:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]
        return await edit(q, ("📘📸 Pilih Page Facebook tujuan (IG ikut jika tertaut):" if pages else "📘📸 Meta belum login.") +
                          "\nPakai App ID/Secret dari app Meta milik akun ini.", KB(rows))
    if d.startswith("mp:"):
        _, aid, pid = d.split(":", 2); AK.meta(aid).choose(pid); return await _tombol(q, "m:" + aid, ud, ctx)
    if d.startswith("mr:"):
        aid = d[3:]; await asyncio.to_thread(AK.meta(aid).muat_ulang); return await _tombol(q, "m:" + aid, ud, ctx)
    if d.startswith("mx:"):
        AK.meta(d[3:]).reset(); return await _tombol(q, "m:" + d[3:], ud, ctx)
    if d.startswith("ms:"):
        ud["await"] = "meta_semua:" + d[3:]
        return await edit(q, "⚡ Kirim 4 nilai dari app Meta akun ini, dipisah spasi (pesan langsung dihapus):\n"
                             "`APP_ID APP_SECRET THREADS_APP_ID THREADS_APP_SECRET`\n\n"
                             "App ID/Secret ada di App settings → Basic. Threads App ID/Secret ada di Use cases → Access the Threads API → Settings.\n"
                             "Setelah itu bot kirim 2 link berurutan: login Facebook (Page + IG), lalu login Threads.", parse_mode="Markdown")
    if d.startswith("ml:"):
        aid = d[3:]; m = AK.meta(aid)
        if not m.has_app():
            ud["await"] = "meta_app:" + aid
            return await edit(q, "Kirim *App ID* dan *App Secret* app Meta akun ini, dipisah spasi.\nRedirect URI app harus `https://localhost/`. Pesan akan dihapus otomatis.", parse_mode="Markdown")
        ud["await"] = "meta_code:" + aid
        return await edit(q, f"1) Buka & izinkan (centang semua Page/IG):\n{m.link_login()}\n\n2) Kirim alamat lengkap halaman localhost yang muncul.")
    # ---------- Threads
    if d.startswith("t:"):
        aid = d[2:]
        return await edit(q, f"🧵 Threads akun ini: {AK.threads(aid).label() or 'belum login'}",
                          KB([[B("🔐 Login Threads", callback_data=f"tl:{aid}")], [B("♻️ Reset key & login", callback_data=f"tx:{aid}")], [B("⬅️ Akun", callback_data=f"a:{aid}")]]))
    if d.startswith("tx:"):
        AK.threads(d[3:]).reset(); return await _tombol(q, "t:" + d[3:], ud, ctx)
    if d.startswith("tl:"):
        aid = d[3:]; t = AK.threads(aid)
        if not t.has_app():
            ud["await"] = "th_app:" + aid
            return await edit(q, "Kirim *Threads App ID* dan *Threads App Secret* dipisah spasi.\nRedirect URI: `https://example.com/`.", parse_mode="Markdown")
        ud["await"] = "th_code:" + aid
        return await edit(q, f"1) Buka dengan akun Threads tujuan & izinkan:\n{t.link_login()}\n\n2) Kirim alamat lengkap halaman example.com yang muncul.")
    # ---------- create video
    if d == "bv":
        return await edit(q, "🎬 Untuk akun mana?", menu_akun_list(prefix="bv:"))
    if d.startswith("bv:"):
        aid = d[3:]; a = AK.baca(aid); kurang = AK.siap(a)
        if kurang: return await edit(q, "⚠️ Lengkapi dulu: " + ", ".join(kurang), kb_akun(a))
        return await edit(q, f"🎬 {nm(a)} · {AK.niche_akun(a)['nama']}\nMau dibuat dari apa?",
                          KB([[B("🤖 Otomatis (Claude pilih topik)", callback_data=f"go:{aid}:otomatis")],
                              [B("💡 Saya kasih topik/arahan", callback_data=f"go:{aid}:topik")],
                              [B("✍️ Naskah saya sendiri", callback_data=f"go:{aid}:naskah")],
                              [B("🎙️ Upload suara saya", callback_data=f"go:{aid}:suara")], [B("⬅️", callback_data="bv")]]))
    if d.startswith("go:"):
        _, aid, mode = d.split(":")
        if mode == "suara" and AK.baca(aid).get("format") == "sketsa":
            return await edit(q, "🎙️ Upload suara hanya untuk format Narasi. Sketsa ayam memakai suara tiap pemeran.", KB([[B("⬅️", callback_data=f"bv:{aid}")]]))
        if mode == "otomatis":
            jid = await antri(q.message.chat_id, "konten", akun=aid, mode="otomatis")
            return await edit(q, f"🤖 Masuk antrian ({jid}).", menu_utama())
        ud["await"] = f"{mode}:{aid}"
        msg = {"topik": "💡 Kirim topik/arahan (mis. `kenapa orang susah nabung padahal gaji naik`).",
               "naskah": "✍️ Kirim naskahnya (teks atau file .txt). Dipakai apa adanya. Untuk sketsa tulis per baris `Nama: kalimat`.",
               "suara": "🎙️ Kirim suaranya: voice note, mp3, m4a, ogg, wav, 3gp, amr, bahkan video (semua format). Naskah boleh di caption."}[mode]
        return await edit(q, msg, parse_mode="Markdown")
    if d.startswith("proses:"):
        p = ud.pop("pending", None); ud.pop("await", None)
        if not p: return await edit(q, "Tidak ada suara tertunda.")
        jid = await antri(q.message.chat_id, "konten", akun=p["akun"], mode="suara", audio=p["audio"])
        return await edit(q, f"🎙️ Masuk antrian ({jid}).", menu_utama())
    # ---------- ads
    if d == "ik:mulai":
        ud.clear(); ud["iklan"] = {"fotos": [], "dir": os.path.join(TMP, "iklan_" + uuid.uuid4().hex[:6])}; os.makedirs(ud["iklan"]["dir"], exist_ok=True)
        ud["await"] = "iklan_foto"
        return await edit(q, "🛒 Kirim foto produk (1–6 foto; boleh sebagai foto atau file). Kalau sudah, tekan ✅ Lanjut.",
                          KB([[B("✅ Lanjut", callback_data="ik:info")], [B("✖️ Batal", callback_data="home")]]))
    if d == "ik:info":
        if not ud.get("iklan", {}).get("fotos"): return await q.message.reply_text("Kirim minimal 1 foto dulu.")
        ud["await"] = "iklan_info"
        return await edit(q, "📝 Kirim info produk: nama, harga/diskon, kelebihan, link produk (boleh salah satu). Atau lewati.",
                          KB([[B("⏭️ Lewati", callback_data="ik:suara")]]))
    if d == "ik:suara":
        ud["await"] = "iklan_audio"
        return await edit(q, "🎙️ Suara iklan?\n• Kirim rekaman suaramu sekarang (format apa saja), atau\n• Pilih suara AI:",
                          KB([[B("🗣️ ElevenLabs", callback_data="ikv:elevenlabs:0"), B("🗣️ fal", callback_data="ikv:fal:0")], [B("✖️ Batal", callback_data="home")]]))
    if d.startswith("ikv:"):
        _, prov, page = d.split(":"); page = int(page)
        if "voices" not in ud or ud.get("voices_prov") != prov:
            ud["voices"] = await asyncio.to_thread(V.daftar_suara, store, prov); ud["voices_prov"] = prov
        vs = ud["voices"]; rows = [[B(f"{v['name']} · {v['gender']}".strip(" ·")[:40], callback_data=f"ikp:{i}")] for i, v in enumerate(vs[page * 8:(page + 1) * 8], page * 8)]
        nav = ([B("◀️", callback_data=f"ikv:{prov}:{page - 1}")] if page else []) + ([B("▶️", callback_data=f"ikv:{prov}:{page + 1}")] if (page + 1) * 8 < len(vs) else [])
        if nav: rows.append(nav)
        return await edit(q, "🗣️ Pilih suara iklan:", KB(rows))
    if d.startswith("ikp:"):
        v = ud["voices"][int(d[4:])]; ik = ud.pop("iklan"); ud.pop("await", None)
        nar = {"provider": ud["voices_prov"], "voice_id": v["id"], "voice_name": v["name"], "settings": dict(V.DEFAULT_SETTINGS, **V.PRESET["ekspresif"])}
        jid = await antri(q.message.chat_id, "iklan", fotos=ik["fotos"], info=ik.get("info", ""), narator=nar)
        return await edit(q, f"🛒 Iklan masuk antrian ({jid}).", menu_utama())
    # ---------- status / jobs
    if d == "st": return await edit(q, teks_status(), KB([[B("⛔ Batalkan yang berjalan", callback_data="cancel")], [B("⬅️ Menu", callback_data="home")]]))
    if d == "cancel": CUR["cancel"] = True; return await edit(q, "⛔ Membatalkan job berjalan…", menu_utama())
    if d.startswith("up:"):
        _, plat, jid = d.split(":", 2); return await unggah_job(q, jid, None if plat == "all" else [plat])
    if d.startswith("hf:"):
        jd = os.path.join(JOBS, d[3:]); UP.hapus_file(jd)
        return await q.edit_message_reply_markup(KB([[B("🗑️ File dihapus", callback_data="noop")]]))
    # ---------- settings
    if d == "set": return await edit(q, "⚙️ Pengaturan", menu_set())
    if d.startswith("k:"):
        p = d[2:]; return await edit(q, f"🔑 API key {p} (dipakai bergiliran; yang habis/ditolak otomatis dilewati 6 jam)", kb_keys(p))
    if d.startswith("ka:"):
        ud["await"] = "key:" + d[3:]
        return await edit(q, f"Kirim API key {d[3:]} (boleh banyak, satu per baris). Pesan langsung dihapus.")
    if d.startswith("kd:"):
        _, p, i = d.split(":"); store.update(lambda s: s["keys"][p].pop(int(i)) if int(i) < len(s["keys"][p]) else None)
        return await edit(q, f"🔑 API key {p}", kb_keys(p))
    if d.startswith("kr:"):
        store.update(lambda s: s.__setitem__("parked", {})); return await edit(q, f"🔑 API key {d[3:]}", kb_keys(d[3:]))
    if d == "pbg":
        store.update(lambda s: s.__setitem__("potong_bg", not s.get("potong_bg", True))); return await edit(q, "⚙️ Pengaturan", menu_set())
    if d == "musik":
        fs = sorted(os.listdir(MUSIK)); ud["await"] = "musik"
        rows = [[B(f"🗑️ {f[:40]}", callback_data=f"md:{i}")] for i, f in enumerate(fs)] + [[B("⬅️ Pengaturan", callback_data="set")]]
        return await edit(q, "🎵 Musik latar (dipilih acak, otomatis mengecil saat narator bicara). Kirim file audio untuk menambah.\n"
                             "Pakai musik bebas royalti / milikmu sendiri.", KB(rows))
    if d.startswith("md:"):
        fs = sorted(os.listdir(MUSIK)); i = int(d[3:])
        if i < len(fs): os.remove(os.path.join(MUSIK, fs[i]))
        return await _tombol(q, "musik", ud, ctx)
    if d == "upd": return await update_kode(q)


async def kirim_preview_ayam(msg, p):
    def gambar():
        import cairocffi as cairo
        from engine.motion.kanvas import Gaya
        from engine.motion.tokoh import ayam
        k = {"palet": "krem_hangat", "font": "poppins", "background": "glow", "ilustrasi": "flat", "tokoh": "hoodie", "gerak": "halus",
             "transisi": "zoom", "subtitle": "besar", "layout": "judul_atas", "kamera": "diam", "judul": "polos", "proporsi": "standar"}
        g = Gaya(k, None); sfc = cairo.ImageSurface(cairo.FORMAT_RGB24, 540, 600); c = cairo.Context(sfc)
        c.set_source_rgb(*g.bg); c.paint(); ayam(c, g, 270, 560, 1.1, pose="wave", t=0.2, mood="happy", warna=p.get("warna", "putih"), aksesori=p.get("aksesori", ""))
        path = os.path.join(TMP, f"ayam_{p['id']}.png"); sfc.write_to_png(path); return path
    try:
        path = await asyncio.to_thread(gambar)
        with open(path, "rb") as fh: await msg.reply_photo(fh, caption=f"🐔 {p['nama']}")
    except Exception as e:
        log.warning("preview ayam: %s", e)


# ================================================================ text
@owner
async def teks_masuk(update: Update, ctx):
    ud = ctx.user_data; aw = ud.get("await") or ""; txt = (update.message.text or "").strip(); m = update.message
    try:
        return await _teks(update, ctx, ud, aw, txt, m)
    except Exception as e:
        log.error(traceback.format_exc()); await m.reply_text(f"❌ {str(e)[:500]}")


async def _teks(update, ctx, ud, aw, txt, m):
    key, _, aid = aw.partition(":")
    if aw == "akun_baru":
        ud.pop("await"); aid = AK.buat(txt); a = AK.baca(aid)
        return await m.reply_text("✅ Akun dibuat. Lengkapi: niche, suara, gaya narator, lalu login platform.\n\n" + teks_akun(a), reply_markup=kb_akun(a), parse_mode="Markdown")
    if key == "niche_custom":
        ud.pop("await"); AK.kunci_niche(aid, None, custom_nama=txt); a = AK.baca(aid)
        return await m.reply_text("✅ Niche dikunci.\n\n" + teks_akun(a), reply_markup=kb_akun(a), parse_mode="Markdown")
    if key == "pemeran_baru":
        ud.pop("await"); nama, _, sifat = txt.partition("-"); i = AK.tambah_pemeran(aid, nama.strip() or "Ayam", sifat.strip())
        p = AK.baca(aid)["pemeran"][i]; await kirim_preview_ayam(m, p)
        ud["voice_for"] = i
        return await m.reply_text(f"✅ {p['nama']} ditambahkan. Sekarang pilih suaranya:",
                                  reply_markup=KB([[B("ElevenLabs", callback_data=f"vp:{aid}:elevenlabs:0"), B("fal", callback_data=f"vp:{aid}:fal:0")]]))
    if key == "persona":
        ud.pop("await"); AK.ubah(aid, lambda x: x.__setitem__("persona", {"id": "custom", "nama": "Custom", "teks": txt})); a = AK.baca(aid)
        return await m.reply_text("✅ Gaya narator dikunci.\n\n" + teks_akun(a), reply_markup=kb_akun(a), parse_mode="Markdown")
    if key == "jadwal":
        ud.pop("await")
        if txt.lower() == "hapus": jam = []
        else:
            jam = []
            for t in txt.replace(",", " ").split():
                hh, _, mm = t.replace(".", ":").partition(":")
                if hh.isdigit() and int(hh) < 24 and (mm or "0").isdigit() and int(mm or 0) < 60: jam.append(f"{int(hh):02d}:{int(mm or 0):02d}")
        AK.ubah(aid, lambda x: x.__setitem__("jadwal", sorted(set(jam)))); a = AK.baca(aid)
        return await m.reply_text(f"✅ Jadwal: {', '.join(a['jadwal']) or '—'} ({len(a['jadwal'])} video/hari). Nyalakan 'Otomatis' di menu Jadwal.", reply_markup=kb_akun(a))
    if key == "key":
        prov = aid; ks = [k.strip() for k in txt.replace(",", "\n").split() if len(k.strip()) > 15]
        try: await m.delete()
        except Exception: pass
        store.update(lambda s: s["keys"][prov].extend([k for k in ks if k not in s["keys"][prov]])); ud.pop("await")
        return await update.effective_chat.send_message(f"✅ {len(ks)} key {prov} disimpan.", reply_markup=kb_keys(prov))
    if key == "meta_semua":
        parts = txt.split()
        try: await m.delete()
        except Exception: pass
        if len(parts) < 4: return await update.effective_chat.send_message("Format: APP_ID APP_SECRET THREADS_APP_ID THREADS_APP_SECRET (4 nilai).")
        AK.meta(aid).set_app(parts[0], parts[1]); AK.threads(aid).set_app(parts[2], parts[3])
        ud["await"] = "meta_code:" + aid; ud["lanjut_threads"] = aid
        return await update.effective_chat.send_message(f"🔐 Langkah 1/2 — Facebook + Instagram\nBuka & izinkan (centang Page dan IG-nya):\n{AK.meta(aid).link_login()}\n\n"
                                                        "Lalu kirim alamat lengkap halaman localhost yang muncul.", disable_web_page_preview=True)
    if key in ("meta_app", "th_app"):
        parts = txt.split()
        try: await m.delete()
        except Exception: pass
        if len(parts) < 2: return await update.effective_chat.send_message("Format: APP_ID APP_SECRET")
        obj = AK.meta(aid) if key == "meta_app" else AK.threads(aid); obj.set_app(parts[0], parts[1])
        ud["await"] = ("meta_code:" if key == "meta_app" else "th_code:") + aid
        return await update.effective_chat.send_message(f"🔐 Tersimpan. 1) Buka & izinkan:\n{obj.link_login()}\n\n2) Kirim alamat lengkap halaman yang muncul setelah izin.", disable_web_page_preview=True)
    if key == "yt_client":
        parts = txt.split()
        try: await m.delete()
        except Exception: pass
        if len(parts) < 2 or ".apps.googleusercontent.com" not in parts[0]:
            return await update.effective_chat.send_message("Format: CLIENT_ID CLIENT_SECRET (Client ID diakhiri .apps.googleusercontent.com).")
        y = AK.yt(aid); y.set_id_secret(parts[0], parts[1], parts[2] if len(parts) > 2 and parts[2].startswith("http") else None)
        url = y.auth_url(); ud["await"] = "yt_code:" + aid
        return await update.effective_chat.send_message(f"🔐 Tersimpan.\n1) Buka link ini dengan akun Google pemilik channel & izinkan semua:\n{url}\n\n"
                                                        "2) Browser membuka halaman localhost yang gagal dimuat (itu normal). Salin SELURUH alamatnya lalu kirim ke sini.",
                                                        disable_web_page_preview=True)
    if key in ("meta_code", "th_code", "yt_code"):
        ud.pop("await")
        try:
            if key == "meta_code":
                pages = await asyncio.to_thread(AK.meta(aid).exchange, txt); res = f"✅ Meta tersambung: {len(pages)} Page. Tujuan: {AK.meta(aid).label()}"
                if ud.pop("lanjut_threads", None) == aid and AK.threads(aid).has_app():
                    ud["await"] = "th_code:" + aid
                    return await m.reply_text(res + f"\n\n🔐 Langkah 2/2 — Threads\nBuka dengan akun Threads tujuan & izinkan:\n{AK.threads(aid).link_login()}\n\n"
                                              "Lalu kirim alamat lengkap halaman example.com yang muncul.", disable_web_page_preview=True)
            elif key == "th_code":
                u = await asyncio.to_thread(AK.threads(aid).exchange, txt); res = f"✅ Threads tersambung: @{u}"
            else:
                ch = await asyncio.to_thread(AK.yt(aid).finish, txt); res = f"✅ YouTube tersambung: {ch}"
        except Exception as e:
            res = f"❌ Gagal login: {str(e)[:400]}"
        a = AK.baca(aid); return await m.reply_text(res + "\n\n" + teks_akun(a), reply_markup=kb_akun(a), parse_mode="Markdown")
    if key in ("topik", "naskah"):
        ud.pop("await"); jid = await antri(m.chat_id, "konten", akun=aid, mode=key, teks=txt)
        return await m.reply_text(f"{'💡' if key == 'topik' else '✍️'} Masuk antrian ({jid}).", reply_markup=menu_utama())
    if key == "suara_naskah":
        p = ud.pop("pending", None); ud.pop("await")
        jid = await antri(m.chat_id, "konten", akun=p["akun"], mode="suara", teks=txt, audio=p["audio"])
        return await m.reply_text(f"🎙️ Suara + naskah masuk antrian ({jid}).", reply_markup=menu_utama())
    if aw == "iklan_info":
        ud["iklan"]["info"] = txt; return await _tombol_msg(m, ud, "ik:suara", ctx)
    await m.reply_text("Pilih menu:", reply_markup=menu_utama())


async def _tombol_msg(m, ud, d, ctx):
    class Q:  # minimal stand-in so text input can continue a button flow
        message = m
        async def edit_message_text(self, text, reply_markup=None, **kw): return await m.reply_text(text, reply_markup=reply_markup, **kw)
        async def answer(self): pass
    return await _tombol(Q(), d, ud, ctx)


# ================================================================ files (any format)
@owner
async def file_masuk(update: Update, ctx):
    ud = ctx.user_data; m = update.message; aw = ud.get("await") or ""
    key, _, aid = aw.partition(":")
    f = m.voice or m.audio or m.video or m.video_note or m.document or (m.photo[-1] if m.photo else None)
    if not f: return
    if getattr(f, "file_size", 0) and f.file_size > MAX_MB * 1024 * 1024:
        return await m.reply_text(f"⚠️ File {f.file_size // 1048576} MB melebihi batas bot Telegram ({MAX_MB} MB). Kompres dulu, atau pasang Bot API lokal (lihat README).")
    name = getattr(f, "file_name", None) or ""
    ext = os.path.splitext(name)[1].lower()
    if not ext:
        ext = ".jpg" if m.photo else ".ogg" if m.voice else ".mp4" if (m.video or m.video_note) else ".bin"
    tf = await f.get_file(); path = os.path.join(TMP, uuid.uuid4().hex[:10] + ext); await tf.download_to_drive(path)
    # --- by state
    if key == "yt_client":
        ud.pop("await"); shutil.move(path, os.path.join(AK.dir_akun(aid), "yt_client.json")); y = AK.yt(aid); url = y.auth_url(); ud["await"] = "yt_code:" + aid
        return await m.reply_text(f"✅ Client tersimpan.\n1) Buka & izinkan:\n{url}\n\n2) Kirim alamat localhost yang muncul.", disable_web_page_preview=True)
    if aw == "iklan_foto" and (m.photo or ext in (".jpg", ".jpeg", ".png", ".webp", ".heic")):
        ud["iklan"]["fotos"].append(path)
        return await m.reply_text(f"📷 Foto {len(ud['iklan']['fotos'])} diterima.", reply_markup=KB([[B("✅ Lanjut", callback_data="ik:info")]]))
    if ext in (".txt", ".md") and key in ("naskah", "topik", "suara_naskah"):
        m.text = open(path, encoding="utf-8", errors="ignore").read(); os.remove(path); return await teks_masuk(update, ctx)
    if aw == "musik":
        dst = os.path.join(MUSIK, (name or os.path.basename(path)).replace("/", "_")); shutil.move(path, dst)
        return await m.reply_text(f"🎵 Musik ditambahkan: {os.path.basename(dst)}")
    if aw == "iklan_audio":
        ik = ud.pop("iklan"); ud.pop("await")
        jid = await antri(m.chat_id, "iklan", fotos=ik["fotos"], info=ik.get("info", ""), audio=path)
        return await m.reply_text(f"🛒 Iklan dengan suaramu masuk antrian ({jid}).", reply_markup=menu_utama())
    if key == "suara":
        cap = (m.caption or "").strip()
        if cap:
            ud.pop("await"); jid = await antri(m.chat_id, "konten", akun=aid, mode="suara", teks=cap, audio=path)
            return await m.reply_text(f"🎙️ Suara + naskah masuk antrian ({jid}).", reply_markup=menu_utama())
        ud["pending"] = {"akun": aid, "audio": path}; ud["await"] = "suara_naskah:" + aid
        return await m.reply_text("Suara diterima. Kirim naskahnya (subtitle lebih akurat) atau langsung proses:",
                                  reply_markup=KB([[B("▶️ Proses tanpa naskah", callback_data="proses:x")]]))
    await m.reply_text("File diterima, tapi saya belum tahu untuk apa. Mulai dari menu dulu.", reply_markup=menu_utama())


# ================================================================ queue
def job_baru(): return dt.datetime.now(TZ).strftime("%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]


async def antri(chat, jenis, upload_at=None, **kw):
    jid = job_baru(); d = os.path.join(JOBS, jid); os.makedirs(d, exist_ok=True)
    for k in ("audio",):
        if kw.get(k): dst = os.path.join(d, "masuk" + os.path.splitext(kw[k])[1]); shutil.move(kw[k], dst); kw[k] = dst
    if kw.get("fotos"):
        new = []
        for i, f in enumerate(kw["fotos"], 1):
            dst = os.path.join(d, f"masuk_foto{i}" + os.path.splitext(f)[1]); shutil.move(f, dst); new.append(dst)
        kw["fotos"] = new
    job = dict(id=jid, jenis=jenis, chat=chat, status="antri", dibuat=time.time(), upload_at=upload_at, **kw)
    json.dump(job, open(os.path.join(d, "job.json"), "w"), ensure_ascii=False)
    await QUEUE.put(jid); return jid


def baca_job(jid):
    try: return json.load(open(os.path.join(JOBS, jid, "job.json")))
    except Exception: return None


def tulis_job(job): json.dump(job, open(os.path.join(JOBS, job["id"], "job.json"), "w"), ensure_ascii=False)


def teks_status():
    rows = []
    for jid in sorted(os.listdir(JOBS))[-12:]:
        j = baca_job(jid)
        if not j: continue
        a = AK.baca(j.get("akun", "")) if j.get("akun") else None
        up = ""
        if j.get("upload_at") and not j.get("posted"):
            up = " ⏰ " + dt.datetime.fromtimestamp(j["upload_at"], TZ).strftime("%d/%m %H:%M")
        rows.append(f"• {jid} [{j['jenis']}{' · ' + nm(a)[:14] if a else ''}] {j['status']}{up}")
    jad = []
    for a in AK.semua():
        if a.get("auto") and a.get("jadwal"): jad.append(f"• {nm(a)[:20]}: {', '.join(a['jadwal'])}")
    return "📋 Job terakhir:\n" + ("\n".join(rows) or "(kosong)") + "\n\n⏰ Jadwal otomatis aktif:\n" + ("\n".join(jad) or "(tidak ada)")


def kb_hasil(jid, posted, plats):
    rows, row = [], []
    for p in plats:
        if posted.get(p): rows.append([B(f"✅ {PL[p]}", url=posted[p])])
        else: row.append(B(PL[p], callback_data=f"up:{p}:{jid}"))
    if row: rows.insert(0, row)
    if any(not posted.get(p) for p in plats): rows.append([B("🚀 Upload ke semua sekarang", callback_data=f"up:all:{jid}")])
    rows.append([B("🗑️ Hapus file", callback_data=f"hf:{jid}")])
    return KB(rows)


async def worker(app):
    loop = asyncio.get_running_loop()
    from engine import pipeline as P
    while True:
        jid = await QUEUE.get(); job = baca_job(jid)
        if not job or job["status"] not in ("antri",): continue
        chat = job["chat"]; d = os.path.join(JOBS, jid); CUR.update(job=jid, cancel=False)
        msg = await app.bot.send_message(chat, f"⏳ Mulai {jid} ({job['jenis']})"); last = {"t": 0}

        def progress(txt):
            if time.time() - last["t"] < 6: return
            last["t"] = time.time()
            asyncio.run_coroutine_threadsafe(msg.edit_text(f"⏳ {jid}\n{txt}"[:4000]), loop)
            job["status"] = txt[:60]; tulis_job(job)
        try:
            job["status"] = "proses"; tulis_job(job)
            if job["jenis"] == "konten":
                a = AK.baca(job["akun"])
                if not a: raise RuntimeError("Akun sudah dihapus.")
                res = await asyncio.to_thread(P.konten, d, a, store, job.get("mode", "otomatis"), job.get("teks"), job.get("audio"), progress, lambda: CUR["cancel"])
            else:
                res = await asyncio.to_thread(P.iklan, d, store, job["fotos"], job.get("info", ""), job.get("audio"), job.get("narator"),
                                              store.get().get("potong_bg", True), 35, progress, lambda: CUR["cancel"])
            job.update(status="siap", video=res["video"], meta=res["meta"], judul=res["plan"].get("judul"), sumber=res["plan"].get("sumber"),
                       telegram=res.get("telegram"), durasi=res.get("durasi"))
            tulis_job(job)
            try: await msg.delete()
            except Exception: pass
            try:
                await kirim_hasil(app, job, res)
            except Exception as e:   # video sudah jadi — jangan ditandai gagal
                log.error(traceback.format_exc())
                await app.bot.send_message(chat, f"✅ Video {jid} sudah jadi, tapi gagal dikirim ({str(e)[:300]}).\nKirim ulang dengan: /kirim {jid}")
            continue
        except Exception as e:
            log.error(traceback.format_exc()); job["status"] = "gagal"; tulis_job(job)
            await app.bot.send_message(chat, f"❌ {jid} gagal:\n{str(e)[:1500]}")
        finally:
            CUR.update(job=None)


async def kirim_hasil(app, job, res):
    chat = job["chat"]; meta = res["meta"]
    if job["jenis"] == "iklan":
        cap = f"🛒 *Iklan siap* ({res['durasi']:.0f} dtk)\nUpload manual ke TikTok, beri label *konten AI*.\n\nCaption usulan:\n{esc((meta.get('ig_caption') or '')[:600])}"
        with open(res["telegram"], "rb") as fh:
            await app.bot.send_video(chat, fh, caption=cap[:1000], parse_mode="Markdown", supports_streaming=True, read_timeout=600, write_timeout=600)
        with open(res["telegram"], "rb") as fh:
            await app.bot.send_document(chat, fh, filename=f"iklan_{job['id']}.mp4", caption="⬇️ File untuk diunduh", read_timeout=600, write_timeout=600)
        UP.hapus_file(os.path.join(JOBS, job["id"])); return
    a = AK.baca(job["akun"]); plats = UP.aktif(a)
    when = ""
    if job.get("upload_at"):
        when = "\n⏰ Upload otomatis " + dt.datetime.fromtimestamp(job["upload_at"], TZ).strftime("%d/%m %H:%M")
    cap = f"🎬 *{esc(meta.get('yt_judul', ''))}*\n👤 {esc(nm(a))} · {res['durasi']:.0f} dtk{when}\n\n{esc((meta.get('yt_deskripsi') or '')[:500])}"
    with open(res["telegram"], "rb") as fh:
        await app.bot.send_video(chat, fh, caption=cap[:1000], parse_mode="Markdown", supports_streaming=True,
                                 reply_markup=kb_hasil(job["id"], {}, plats), read_timeout=600, write_timeout=600)


async def unggah_job(q, jid, plats):
    j = baca_job(jid)
    if not j or not j.get("video"): return await q.edit_message_reply_markup(KB([[B("File sudah tidak ada", callback_data="noop")]]))
    await q.edit_message_reply_markup(KB([[B("⏳ Mengupload…", callback_data="noop")]]))
    posted, errs = await asyncio.to_thread(UP.unggah, os.path.join(JOBS, jid), plats)
    a = AK.baca(j["akun"]); plats_all = UP.aktif(a) if a else []
    try: await q.edit_message_reply_markup(kb_hasil(jid, posted, plats_all))
    except Exception: pass
    if errs: await q.message.reply_text("⚠️ Sebagian upload gagal:\n" + "\n".join(errs))
    j = baca_job(jid)
    if j and j.get("status") == "terupload_dihapus": await q.message.reply_text(f"✅ {jid} terupload ke semua platform, file video dihapus dari VPS.")


# ================================================================ scheduler
async def jadwal_tick(ctx: ContextTypes.DEFAULT_TYPE):
    app = ctx.application; now = dt.datetime.now(TZ)
    # 1) create jobs ahead of each slot
    for a in AK.semua():
        if not a.get("auto") or not a.get("jadwal") or AK.siap(a): continue
        done = a.get("slot_dibuat", {})
        for hhmm in a["jadwal"]:
            for day in (0, 1):
                slot = (now + dt.timedelta(days=day)).replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]), second=0, microsecond=0)
                key = slot.strftime("%Y-%m-%d %H:%M")
                if key in done or slot < now - dt.timedelta(minutes=30): continue
                if slot - now <= dt.timedelta(minutes=LEAD_MENIT):
                    AK.ubah(a["id"], lambda x: x.setdefault("slot_dibuat", {}).__setitem__(key, 1) or
                            x.__setitem__("slot_dibuat", dict(list(x["slot_dibuat"].items())[-60:])))
                    jid = await antri(OWNER, "konten", upload_at=slot.timestamp(), akun=a["id"], mode="otomatis")
                    log.info("jadwal %s %s -> %s", a["id"], key, jid)
    # 2) upload finished jobs whose time has come
    for jid in sorted(os.listdir(JOBS))[-200:]:
        j = baca_job(jid)
        if not j or j.get("jenis") != "konten" or j.get("status") != "siap" or not j.get("upload_at") or j.get("auto_dicoba"): continue
        if time.time() >= j["upload_at"]:
            j["auto_dicoba"] = True; tulis_job(j)
            posted, errs = await asyncio.to_thread(UP.unggah, os.path.join(JOBS, jid), None)
            a = AK.baca(j["akun"])
            txt = f"⏰ Upload terjadwal {jid} ({nm(a) if a else '?'}):\n" + "\n".join(f"✅ {PL[k]}: {v}" for k, v in posted.items())
            if errs: txt += "\n⚠️ " + "\n⚠️ ".join(errs)
            await app.bot.send_message(OWNER, txt, disable_web_page_preview=True)
    # 3) post comment replies that are due; forward comments that need the owner
    try:
        for txt in await asyncio.to_thread(KOM.tick): await app.bot.send_message(OWNER, txt[:4000], disable_web_page_preview=True)
    except Exception as e:
        log.warning("komentar: %s", e)


# ================================================================ update / init
async def update_kode(q):
    await edit(q, "🔄 Mengambil kode terbaru dari GitHub…")
    r = await asyncio.to_thread(subprocess.run, ["bash", os.path.join(ROOT, "pasang.sh"), "--update"], capture_output=True, text=True, cwd=ROOT)
    await q.message.reply_text(f"{'✅' if r.returncode == 0 else '❌'} Update:\n{(r.stdout + r.stderr)[-1500:]}\n\nBot restart…")
    await asyncio.sleep(1); os._exit(0)


def _pastikan_mesin_arsip():
    """Mesin render Arsip Sinematik (Node + Remotion + Chrome) dipasang di belakang kalau belum siap."""
    if os.path.exists(os.path.join(ROOT, "remotion", "package.json")) and not os.path.exists(os.path.join(ROOT, "remotion", ".siap")):
        try:
            subprocess.run(["systemd-run", "--unit=pm-arsip", "--collect", "-p", f"WorkingDirectory={ROOT}",
                            "bash", os.path.join(ROOT, "pasang.sh"), "--arsip"], capture_output=True, timeout=20)
            log.info("mesin Arsip Sinematik dipasang di belakang (journalctl -u pm-arsip -f)")
        except Exception as e: log.warning("mesin arsip: %s", e)


async def post_init(app):
    global QUEUE
    _pastikan_mesin_arsip()
    QUEUE = asyncio.Queue()
    for jid in sorted(os.listdir(JOBS)):
        j = baca_job(jid)
        if j and j.get("status") not in ("siap", "gagal", "terupload_dihapus") and not j.get("video"):
            j["status"] = "antri"; tulis_job(j); await QUEUE.put(jid)
    app.create_task(worker(app))
    if app.job_queue: app.job_queue.run_repeating(jadwal_tick, interval=60, first=20)


def main():
    tok = os.environ.get("TELEGRAM_TOKEN")
    if not tok: sys.exit("TELEGRAM_TOKEN belum di-set (lihat .env)")
    b = Application.builder().token(tok).post_init(post_init).read_timeout(60).write_timeout(600)
    if os.environ.get("TELEGRAM_API_URL"):  # optional local Bot API server: files up to 2 GB
        u = os.environ["TELEGRAM_API_URL"].rstrip("/"); b = b.base_url(u + "/bot").base_file_url(u + "/file/bot").local_mode(True)
    app = b.build()
    app.add_handler(CommandHandler(["start", "menu"], start))
    app.add_handler(CommandHandler("kirim", kirim_ulang))
    app.add_handler(CallbackQueryHandler(tombol))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO | filters.VIDEO | filters.VIDEO_NOTE | filters.Document.ALL | filters.PHOTO, file_masuk))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, teks_masuk))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
