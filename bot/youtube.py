"""YouTube upload per account (OAuth client 'Desktop app' from that account's own Google Cloud project).
Login: the bot sends a link, you approve, then paste the localhost address back."""
import json, os
os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
REDIRECT_WEB = "http://localhost:3000/api/youtube/callback"   # sama dengan bot-bot lain (sudah terdaftar di Google)
REDIRECT_DESKTOP = "http://localhost"
_FLOWS = {}


class YT:
    def __init__(self, data_dir):
        self.dir = data_dir
        self.client = os.path.join(data_dir, "yt_client.json"); self.token = os.path.join(data_dir, "yt_token.json")
        self.tunda = os.path.join(data_dir, "yt_login.json")

    def has_client(self): return os.path.exists(self.client)

    def set_id_secret(self, cid, secret, redirect=None):
        """Client ID + Secret yang sama dengan bot lain (tanpa file json)."""
        data = {"web": {"client_id": cid.strip(), "client_secret": secret.strip(), "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                        "token_uri": "https://oauth2.googleapis.com/token", "redirect_uris": [redirect or REDIRECT_WEB]}}
        open(self.client, "w").write(json.dumps(data)); os.chmod(self.client, 0o600)

    def _redirect(self):
        d = json.load(open(self.client))
        if "web" in d: return (d["web"].get("redirect_uris") or [REDIRECT_WEB])[0]
        return REDIRECT_DESKTOP

    def creds(self):
        if not os.path.exists(self.token): return None
        c = Credentials.from_authorized_user_file(self.token, SCOPES)
        if c and c.expired and c.refresh_token:
            c.refresh(Request()); open(self.token, "w").write(c.to_json())
        return c if c and c.valid else None

    def _flow(self):
        return Flow.from_client_secrets_file(self.client, scopes=SCOPES, redirect_uri=self._redirect())

    def auth_url(self):
        f = self._flow()
        url, state = f.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
        _FLOWS[self.dir] = f
        open(self.tunda, "w").write(json.dumps({"verifier": getattr(f, "code_verifier", None), "state": state})); os.chmod(self.tunda, 0o600)
        return url

    def finish(self, pasted):
        f = _FLOWS.get(self.dir)
        if not f:   # bot sempat restart: bangun ulang dengan verifier yang disimpan
            f = self._flow()
            try: f.code_verifier = json.load(open(self.tunda)).get("verifier")
            except Exception: pass
        pasted = pasted.strip()
        if pasted.startswith("http"):
            pasted = pasted.replace("https://localhost", "http://localhost", 1)
            if "code=" not in pasted: raise ValueError("Alamatnya tidak berisi kode. Salin SELURUH isi address bar halaman localhost.")
            f.fetch_token(authorization_response=pasted)
        else: f.fetch_token(code=pasted)
        open(self.token, "w").write(f.credentials.to_json()); os.chmod(self.token, 0o600)
        _FLOWS.pop(self.dir, None)
        try: os.remove(self.tunda)
        except Exception: pass
        return self.channel()

    def channel(self):
        c = self.creds()
        if not c: return None
        it = build("youtube", "v3", credentials=c, cache_discovery=False).channels().list(part="snippet", mine=True).execute().get("items", [])
        return it[0]["snippet"]["title"] if it else "(channel)"

    def reset(self):
        for p in (self.client, self.token, self.tunda):
            if os.path.exists(p): os.remove(p)

    def upload(self, path, title, description, tags, privacy="public"):
        c = self.creds()
        if not c: raise RuntimeError("YouTube belum login.")
        yt = build("youtube", "v3", credentials=c, cache_discovery=False)
        if "#shorts" not in (description or "").lower(): description = (description or "") + "\n\n#shorts"
        body = {"snippet": {"title": (title or "Video")[:95], "description": description[:4900], "tags": tags or [], "categoryId": "27", "defaultLanguage": "id"},
                "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
        req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(path, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4"))
        resp = None
        while resp is None: _, resp = req.next_chunk()
        return f"https://youtube.com/shorts/{resp['id']}"
