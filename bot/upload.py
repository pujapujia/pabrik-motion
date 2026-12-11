"""Upload one finished job to an account's platforms. Order: YouTube → Facebook → Instagram → Threads
(Threads reuses the Facebook Reel URL). Each platform gets its own caption/hashtags (IG max 5, Threads 1 tag).
When every enabled platform has succeeded, the video files are deleted (job.json with links/metadata stays)."""
import json, os
from . import akun as AK

NAMA = {"yt": "▶️ YouTube", "fb": "📘 Facebook", "ig": "📸 Instagram", "th": "🧵 Threads"}


def caption(meta, plat):
    if plat == "ig": return ((meta.get("ig_caption") or meta.get("yt_judul", "")) + "\n\n" + " ".join(meta.get("ig_hashtag", [])[:5])).strip()
    if plat == "fb": return ((meta.get("fb_caption") or meta.get("yt_judul", "")) + "\n\n" + " ".join(meta.get("fb_hashtag", [])[:5])).strip()
    if plat == "th": return (meta.get("threads_teks") or meta.get("yt_judul", ""))[:480]
    return ""


def yt_desc(meta, sumber):
    d = (meta.get("yt_deskripsi") or "").strip()
    if sumber:
        d += "\n\nSumber:\n" + "\n".join(f"- {s.get('url')}" for s in sumber[:5] if s.get("url"))
    return (d + "\n\n" + " ".join(meta.get("yt_hashtag", [])[:5])).strip()


def aktif(a):
    """platforms this account has switched on AND logged in"""
    aid = a["id"]; on = a.get("platform", {}); out = []
    try:
        if on.get("yt") and AK.yt(aid).creds(): out.append("yt")
    except Exception: pass
    m = AK.meta(aid)
    if on.get("fb") and m.ready_fb(): out.append("fb")
    if on.get("ig") and m.ready_ig(): out.append("ig")
    if on.get("th") and AK.threads(aid).ready(): out.append("th")
    return out


def hapus_file(jobdir):
    for f in os.listdir(jobdir):
        if f.endswith((".mp4", ".wav", ".mp3")) or f.startswith("foto"):
            try: os.remove(os.path.join(jobdir, f))
            except Exception: pass


def unggah(jobdir, plats=None):
    """returns (posted dict, errors list). Blocking — call in a thread."""
    p = os.path.join(jobdir, "job.json"); job = json.load(open(p))
    a = AK.baca(job["akun"])
    if not a: return {}, ["Akun sudah dihapus."]
    target = plats or aktif(a)
    posted = job.setdefault("posted", {}); errs = []
    meta = job.get("meta", {}); video = job.get("video")
    if not video or not os.path.exists(video): return posted, ["File video sudah tidak ada."]
    for plat in ("yt", "fb", "ig", "th"):
        if plat not in target or posted.get(plat): continue
        try:
            if plat == "yt":
                posted["yt"] = AK.yt(a["id"]).upload(video, meta.get("yt_judul"), yt_desc(meta, job.get("sumber")), meta.get("yt_tag"), a.get("yt_privacy", "public"))
            elif plat == "fb":
                vid, posted["fb"] = AK.meta(a["id"]).upload_fb(video, caption(meta, "fb")); job["fb_vid"] = vid
                from . import komentar as KOM; KOM.catat_video(a["id"], vid)
            elif plat == "ig":
                _, posted["ig"] = AK.meta(a["id"]).upload_ig(video, caption(meta, "ig"))
            elif plat == "th":
                src = AK.meta(a["id"]).fb_source(job["fb_vid"]) if job.get("fb_vid") else None
                _, posted["th"] = AK.threads(a["id"]).upload(video, caption(meta, "th"), src, tag=meta.get("threads_tag") or None)
        except Exception as e:
            errs.append(f"{NAMA[plat]}: {str(e)[:300]}")
        json.dump(job, open(p, "w"), ensure_ascii=False)
    want = aktif(a)
    if want and all(posted.get(x) for x in want) and os.getenv("HAPUS_SETELAH_UPLOAD", "1") == "1":
        hapus_file(jobdir); job["status"] = "terupload_dihapus"; job["video"] = None
        json.dump(job, open(p, "w"), ensure_ascii=False)
    return posted, errs
