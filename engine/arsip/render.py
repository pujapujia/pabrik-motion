"""Render Arsip Sinematik dengan Remotion (remotion/render.mjs, 1 proses Chrome).
Aset disajikan sementara lewat server lokal 127.0.0.1 (hanya folder job & gudang foto arsip)."""
import ctypes, functools, gc, http.server, json, os, subprocess, threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
ENGINE = os.path.join(ROOT, "remotion")
TANDA = "@@ASET@@/"      # diganti alamat server lokal saat render


def url(path):
    import urllib.parse
    return TANDA + urllib.parse.quote(os.path.relpath(path, DATA))


class _Diam(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if not self.path.startswith(("/jobs/", "/aset/arsip_bank/")) or ".." in self.path:
            self.send_error(404); return
        super().do_GET()

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*"); super().end_headers()


def _lepas_memori():
    """Chrome butuh ±1 GB: lepas model pemotong foto & Whisper dari memori bot dulu."""
    from . import aset
    from .. import selaras
    aset._sesi.clear()
    for nama in ("_model", "_whisper", "MODEL"):
        if hasattr(selaras, nama): setattr(selaras, nama, None)
    gc.collect()
    try: ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception: pass


def _jalan(pp, tmp, progress, cancel):
    env = dict(os.environ, CONC=os.environ.get("RENDER_CONC", "1"))
    p = subprocess.Popen(["node", os.path.join(ENGINE, "render.mjs"), pp, tmp, "arsip-sinematik"], cwd=ENGINE, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ekor, last = [], -1
    for line in p.stdout:
        line = line.strip()
        if cancel and cancel():
            p.kill(); raise RuntimeError("Dibatalkan.")
        if line.startswith("{"):
            try:
                js = json.loads(line)
                if "progress" in js:
                    pr = int(js["progress"] * 100)
                    if progress and pr // 5 != last // 5: progress(f"🎞️ Render kamera 3D… {pr}%")
                    last = pr
                continue
            except ValueError: pass
        if line: ekor = (ekor + [line])[-25:]
    return p.wait() == 0 and os.path.exists(tmp), ekor


def render(props, job, progress=None, cancel=None):
    if not os.path.exists(os.path.join(ENGINE, ".siap")) and not os.environ.get("ARSIP_TANPA_CEK"):
        raise RuntimeError("Mesin Arsip Sinematik masih dipasang di VPS (±5 menit setelah Update). Coba lagi sebentar lagi; "
                           "cek: journalctl -u pm-arsip -f")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Diam, directory=DATA))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}/"
        pp = os.path.join(job, "arsip_props.json")
        open(pp, "w").write(json.dumps(props, ensure_ascii=False).replace(TANDA, base))
        out = os.path.join(job, "video.mp4"); tmp = os.path.join(job, "video.tmp.mp4")
        _lepas_memori()
        for coba in (1, 2):
            ok, ekor = _jalan(pp, tmp, progress, cancel)
            if ok:
                os.replace(tmp, out); return out
            teks = " ".join(ekor)
            if coba == 1 and ("connect to the browser" in teks or "Target closed" in teks or "crashed" in teks.lower()):
                if progress: progress("🎞️ Chrome gagal nyala, dicoba lagi…")
                gc.collect(); continue
            break
        raise RuntimeError("Render gagal: " + " | ".join(ekor[-6:]) +
                           (" — Chrome tidak bisa jalan; kemungkinan memori VPS penuh (tambah swap)." if "connect to the browser" in teks else ""))
    finally:
        srv.shutdown(); srv.server_close()
