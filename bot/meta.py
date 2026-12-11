"""Facebook Page Reels + Instagram Reels via the official Graph API, per account (each account uses its OWN Meta app id/secret).
Ported from blender-doc-engine/bot/meta.py."""
import os, time, json, secrets, urllib.parse
import requests

V = os.getenv("META_VERSI", "v25.0")
GRAPH = f"https://graph.facebook.com/{V}"
REDIRECT = os.getenv("META_REDIRECT", "https://localhost/")
IZIN_FB = ["pages_show_list", "pages_read_engagement", "pages_manage_posts", "pages_manage_engagement", "business_management"]
IZIN_IG = ["instagram_basic", "instagram_content_publish"]


class Meta:
    def __init__(self, data_dir):
        self.file = os.path.join(data_dir, "meta.json"); self.akun_file = os.path.join(data_dir, "akun.json")

    def _ig_aktif(self):
        """ask Instagram permissions only when the account has Instagram switched on"""
        try: return bool(json.load(open(self.akun_file)).get("platform", {}).get("ig", True))
        except Exception: return True

    def data(self): return json.load(open(self.file)) if os.path.exists(self.file) else {}

    def save(self, d):
        json.dump(d, open(self.file, "w"), indent=1); os.chmod(self.file, 0o600)

    def ready_fb(self): return bool(self.data().get("page_id"))
    def ready_ig(self): return bool(self.data().get("ig_id"))
    def has_app(self): return bool(self.data().get("app_id"))

    def set_app(self, aid, secret):
        d = self.data(); d.update(app_id=aid.strip(), app_secret=secret.strip()); self.save(d)

    def reset(self):
        if os.path.exists(self.file): os.remove(self.file)

    @staticmethod
    def _cek(r):
        try: j = r.json()
        except ValueError: j = {}
        if r.status_code >= 400 or "error" in j:
            e = j.get("error", {}); raise RuntimeError(f"Meta {e.get('code')}: {e.get('message') or r.text[:300]}")
        return j

    def link_login(self, ig=None):
        d = self.data()
        if not d.get("app_id"): raise ValueError("App ID Meta belum diisi.")
        if ig is None: ig = self._ig_aktif()
        d["state"] = secrets.token_urlsafe(12); self.save(d)
        q = {"client_id": d["app_id"], "redirect_uri": REDIRECT, "state": d["state"], "response_type": "code", "scope": ",".join(IZIN_FB + (IZIN_IG if ig else []))}
        return f"https://www.facebook.com/{V}/dialog/oauth?" + urllib.parse.urlencode(q)

    def exchange(self, url):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url.strip()).query); d = self.data()
        if "code" not in q: raise ValueError("Alamat itu tidak berisi ?code=. Salin alamat lengkap dari address bar.")
        if q.get("state", [""])[0] != d.get("state"): raise ValueError("Link login kedaluwarsa, minta link baru.")
        short = self._cek(requests.get(f"{GRAPH}/oauth/access_token", params={"client_id": d["app_id"], "client_secret": d["app_secret"],
                                                                              "redirect_uri": REDIRECT, "code": q["code"][0]}, timeout=60))["access_token"]
        long = self._cek(requests.get(f"{GRAPH}/oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": d["app_id"],
                                                                             "client_secret": d["app_secret"], "fb_exchange_token": short}, timeout=60))["access_token"]
        d["user_token"] = long; d.pop("state", None); d["pages"] = self._pages(long)
        if d["pages"] and not d.get("page_id"):
            p = d["pages"][0]; d["page_id"] = p["id"]; d["ig_id"] = (p.get("ig") or {}).get("id")
        self.save(d); return d["pages"]

    def _pages(self, tok):
        out, url, p = [], f"{GRAPH}/me/accounts", {"fields": "id,name,access_token,instagram_business_account{id,username}", "limit": 100, "access_token": tok}
        while url:
            j = self._cek(requests.get(url, params=p, timeout=60)); p = None
            for x in j.get("data", []):
                ig = x.get("instagram_business_account") or {}
                out.append({"id": x["id"], "name": x["name"], "token": x["access_token"], "ig": {"id": ig["id"], "username": ig.get("username", "")} if ig.get("id") else None})
            url = j.get("paging", {}).get("next")
        return out

    def muat_ulang(self):
        d = self.data()
        if not d.get("user_token"): raise RuntimeError("Belum login Meta.")
        d["pages"] = self._pages(d["user_token"]); self.save(d); return d["pages"]

    def choose(self, page_id):
        d = self.data()
        for p in d.get("pages", []):
            if p["id"] == page_id: d["page_id"] = p["id"]; d["ig_id"] = (p.get("ig") or {}).get("id")
        self.save(d)

    def _page(self):
        d = self.data()
        for p in d.get("pages", []):
            if p["id"] == d.get("page_id"): return p
        raise RuntimeError("Page Facebook belum dipilih / login Meta ulang.")

    def label(self):
        try:
            p = self._page(); return p["name"] + (f" + IG @{p['ig']['username']}" if p.get("ig") else "")
        except Exception: return None

    @staticmethod
    def _send(url, token, video):
        n = os.path.getsize(video)
        with open(video, "rb") as fh:
            r = requests.post(url, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(n)}, data=fh, timeout=1800)
        return Meta._cek(r)

    def upload_fb(self, video, caption):
        p = self._page(); tk = p["token"]; pid = p["id"]
        start = self._cek(requests.post(f"{GRAPH}/{pid}/video_reels", data={"upload_phase": "start", "access_token": tk}, timeout=120))
        vid = start["video_id"]
        self._send(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{V}/{vid}", tk, video)
        self._cek(requests.post(f"{GRAPH}/{pid}/video_reels", data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                                                    "description": caption[:2200], "access_token": tk}, timeout=120))
        return vid, f"https://www.facebook.com/reel/{vid}"

    def fb_source(self, vid):
        p = self._page()
        for _ in range(30):
            try:
                src = self._cek(requests.get(f"{GRAPH}/{vid}", params={"fields": "source", "access_token": p["token"]}, timeout=60)).get("source")
                if src: return src
            except Exception: pass
            time.sleep(20)
        return None

    def komentar(self, vid, limit=50):
        """newest top-level comments on one of the Page's reels/videos"""
        p = self._page()
        j = self._cek(requests.get(f"{GRAPH}/{vid}/comments", params={"fields": "id,message,from{id,name},created_time", "filter": "toplevel",
                                                                     "order": "reverse_chronological", "limit": limit, "access_token": p["token"]}, timeout=60))
        return j.get("data", [])

    def balas(self, comment_id, teks):
        p = self._page()
        return self._cek(requests.post(f"{GRAPH}/{comment_id}/comments", data={"message": teks, "access_token": p["token"]}, timeout=60))

    def upload_ig(self, video, caption):
        p = self._page()
        if not p.get("ig"): raise RuntimeError("Page ini tidak tertaut ke akun Instagram profesional.")
        tk = p["token"]; ig = p["ig"]["id"]
        prm = {"media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200], "share_to_feed": "true", "access_token": tk}
        if os.getenv("META_LABEL_AI", "1") == "1": prm["is_ai_generated"] = "true"
        c = self._cek(requests.post(f"{GRAPH}/{ig}/media", data=prm, timeout=120)); cid = c["id"]
        self._send(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{V}/{cid}", tk, video)
        for _ in range(60):
            st = self._cek(requests.get(f"{GRAPH}/{cid}", params={"fields": "status_code,status", "access_token": tk}, timeout=60))
            if st.get("status_code") == "FINISHED": break
            if st.get("status_code") == "ERROR": raise RuntimeError("IG menolak video: " + str(st.get("status")))
            time.sleep(10)
        else: raise RuntimeError("IG terlalu lama memproses video.")
        mid = self._cek(requests.post(f"{GRAPH}/{ig}/media_publish", data={"creation_id": cid, "access_token": tk}, timeout=120))["id"]
        try: link = self._cek(requests.get(f"{GRAPH}/{mid}", params={"fields": "permalink", "access_token": tk}, timeout=60)).get("permalink")
        except Exception: link = None
        return mid, link or f"https://www.instagram.com/{p['ig'].get('username', '')}"
