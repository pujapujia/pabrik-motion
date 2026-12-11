"""Threads via the official API, per account (own Threads app id/secret). Threads pulls the video from a PUBLIC URL:
1) the Facebook Reel's CDN source when Facebook was uploaded first, else 2) a tiny static server on this VPS (PUBLIK_URL).
Ported from blender-doc-engine/bot/threads.py; the public folder is shared by all accounts."""
import os, json, time, secrets, threading, shutil, urllib.parse
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import requests

GRAPH = "https://graph.threads.net"
REDIRECT = os.getenv("THREADS_REDIRECT", "https://example.com/")
IZIN = ["threads_basic", "threads_content_publish"]
PUBLIK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "publik")


class _Quiet(SimpleHTTPRequestHandler):
    def list_directory(self, path): self.send_error(404); return None
    def log_message(self, *a): pass


class Threads:
    _srv = None

    def __init__(self, data_dir):
        self.dir = data_dir; self.file = os.path.join(data_dir, "threads.json")

    def data(self): return json.load(open(self.file)) if os.path.exists(self.file) else {}
    def save(self, d): json.dump(d, open(self.file, "w"), indent=1); os.chmod(self.file, 0o600)
    def ready(self): return bool(self.data().get("token"))
    def has_app(self): return bool(self.data().get("app_id"))
    def label(self): d = self.data(); return ("@" + d["username"]) if d.get("token") else None

    def set_app(self, aid, secret):
        d = self.data(); d.update(app_id=aid.strip(), app_secret=secret.strip()); self.save(d)

    def reset(self):
        if os.path.exists(self.file): os.remove(self.file)

    @staticmethod
    def _cek(r):
        try: j = r.json()
        except ValueError: j = {}
        if r.status_code >= 400 or "error" in j or "error_message" in j:
            e = j.get("error") or {}; raise RuntimeError(f"Threads: {e.get('message') or j.get('error_message') or r.text[:300]}")
        return j

    def link_login(self):
        d = self.data()
        if not d.get("app_id"): raise ValueError("Threads App ID belum diisi.")
        d["state"] = secrets.token_urlsafe(12); self.save(d)
        q = {"client_id": d["app_id"], "redirect_uri": REDIRECT, "scope": ",".join(IZIN), "response_type": "code", "state": d["state"]}
        return "https://threads.net/oauth/authorize?" + urllib.parse.urlencode(q)

    def exchange(self, url):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url.strip().split("#")[0]).query); d = self.data()
        if "code" not in q: raise ValueError("Alamat itu tidak berisi ?code=.")
        if q.get("state", [""])[0] != d.get("state"): raise ValueError("Link login kedaluwarsa, minta link baru.")
        short = self._cek(requests.post(f"{GRAPH}/oauth/access_token", data={"client_id": d["app_id"], "client_secret": d["app_secret"],
                                                                            "grant_type": "authorization_code", "redirect_uri": REDIRECT, "code": q["code"][0]}, timeout=60))
        long = self._cek(requests.get(f"{GRAPH}/access_token", params={"grant_type": "th_exchange_token", "client_secret": d["app_secret"],
                                                                       "access_token": short["access_token"]}, timeout=60))
        me = self._cek(requests.get(f"{GRAPH}/v1.0/me", params={"fields": "id,username", "access_token": long["access_token"]}, timeout=60))
        d.update(token=long["access_token"], user_id=str(me.get("id")), username=me.get("username", ""), refreshed=time.time()); d.pop("state", None)
        self.save(d); return d["username"]

    def _token(self):
        d = self.data()
        if not d.get("token"): raise RuntimeError("Threads belum login.")
        if time.time() - d.get("refreshed", 0) > 30 * 86400:
            try:
                j = self._cek(requests.get(f"{GRAPH}/refresh_access_token", params={"grant_type": "th_refresh_token", "access_token": d["token"]}, timeout=60))
                d.update(token=j["access_token"], refreshed=time.time()); self.save(d)
            except Exception as e: print("threads refresh", e)
        return d["user_id"], d["token"]

    def _public_url(self, video, fb_source=None):
        if fb_source: return fb_source, None
        base = os.getenv("PUBLIK_URL", "").rstrip("/")
        if not base: raise RuntimeError("Threads butuh URL publik: centang Facebook juga, atau isi PUBLIK_URL=http://IP-VPS:8788 di .env.")
        os.makedirs(PUBLIK, exist_ok=True)
        if Threads._srv is None:
            Threads._srv = ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PUBLIK_PORT", "8788"))), partial(_Quiet, directory=PUBLIK))
            threading.Thread(target=Threads._srv.serve_forever, daemon=True).start()
        name = secrets.token_urlsafe(16) + ".mp4"; tmp = os.path.join(PUBLIK, name); shutil.copy(video, tmp)
        return f"{base}/{name}", tmp

    def upload(self, video, text, fb_source=None, tag=None):
        uid, tk = self._token(); url, tmp = self._public_url(video, fb_source)
        try:
            p = {"media_type": "VIDEO", "video_url": url, "text": text[:500], "access_token": tk}
            if tag: p["topic_tag"] = tag
            if os.getenv("META_LABEL_AI", "1") == "1": p["is_made_with_ai"] = "true"
            r = requests.post(f"{GRAPH}/v1.0/{uid}/threads", data=p, timeout=120)
            if r.status_code >= 400 and "topic_tag" in p:
                p.pop("topic_tag"); p["text"] = (text + f" #{tag}")[:500]; r = requests.post(f"{GRAPH}/v1.0/{uid}/threads", data=p, timeout=120)
            cid = self._cek(r)["id"]
            for _ in range(60):
                time.sleep(15)
                st = self._cek(requests.get(f"{GRAPH}/v1.0/{cid}", params={"fields": "status,error_message", "access_token": tk}, timeout=60))
                if st.get("status") == "FINISHED": break
                if st.get("status") in ("ERROR", "EXPIRED"): raise RuntimeError(f"Threads menolak video: {st.get('error_message') or st.get('status')}")
            else: raise RuntimeError("Threads terlalu lama memproses video.")
            pid = self._cek(requests.post(f"{GRAPH}/v1.0/{uid}/threads_publish", data={"creation_id": cid, "access_token": tk}, timeout=120))["id"]
            try: link = self._cek(requests.get(f"{GRAPH}/v1.0/{pid}", params={"fields": "permalink", "access_token": tk}, timeout=60)).get("permalink")
            except Exception: link = None
            return pid, link or f"https://www.threads.net/@{self.data().get('username', '')}"
        finally:
            if tmp and os.path.exists(tmp): os.remove(tmp)
