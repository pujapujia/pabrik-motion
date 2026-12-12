"""Free disk space on the VPS: old finished videos (Telegram already has a copy), old job folders and temp files.
Runs before every render (engine.pipeline) so the disk never fills up."""
import json, os, shutil, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data"); JOBS = os.path.join(DATA, "jobs"); TMP = os.path.join(DATA, "tmp")
SIMPAN_HARI = 3      # finished video files are kept this long
HAPUS_HARI = 10      # whole job folders (logs, plan) are removed after this
SELESAI = ("siap", "gagal", "batal", "terupload_dihapus")
_terakhir = 0.0


def _ukuran(p):
    if os.path.isfile(p): return os.path.getsize(p)
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs if os.path.exists(os.path.join(r, f)))


def bersihkan(paksa=False):
    """returns (GB freed, GB free now). At most once per 30 minutes unless paksa."""
    global _terakhir
    if not paksa and time.time() - _terakhir < 1800: return 0.0, shutil.disk_usage(DATA).free / 1e9
    _terakhir = now = time.time(); lepas = 0
    for jid in os.listdir(JOBS) if os.path.isdir(JOBS) else []:
        d = os.path.join(JOBS, jid)
        if not os.path.isdir(d): continue
        try: j = json.load(open(os.path.join(d, "job.json")))
        except Exception: j = {}
        if j.get("status") not in SELESAI: continue
        if j.get("upload_at") and j["upload_at"] > now and not j.get("auto_dicoba"): continue   # still waiting for its upload slot
        umur = (now - os.path.getmtime(d)) / 86400
        if umur > HAPUS_HARI:
            lepas += _ukuran(d); shutil.rmtree(d, ignore_errors=True)
        elif umur > SIMPAN_HARI:
            for f in os.listdir(d):
                if f.startswith(("part", "foto")) or f.endswith((".wav", ".mp3", ".mp4", ".png", ".jpg", ".webp")):
                    p = os.path.join(d, f)
                    try: lepas += os.path.getsize(p); os.remove(p)
                    except Exception: pass
    for f in os.listdir(TMP) if os.path.isdir(TMP) else []:
        p = os.path.join(TMP, f)
        try:
            if now - os.path.getmtime(p) > 86400:
                lepas += _ukuran(p); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except Exception: pass
    return lepas / 1e9, shutil.disk_usage(DATA).free / 1e9


if __name__ == "__main__":
    g, s = bersihkan(paksa=True); print(f"dilepas {g:.2f} GB, sisa disk {s:.1f} GB")
