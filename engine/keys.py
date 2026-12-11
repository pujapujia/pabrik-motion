"""Multiple API keys per provider (ElevenLabs, fal). Keys are used in turn; a key that runs out or is refused
is parked for 6 hours and skipped automatically. Both providers can be active at the same time."""
import time


class KeyExhausted(Exception):
    pass


class NoKeys(Exception):
    pass


class KeyPool:
    def __init__(self, store, provider):
        self.store = store; self.provider = provider

    def keys(self):
        st = self.store.get(); now = time.time(); parked = st.get("parked", {})
        ks = st.get("keys", {}).get(self.provider, [])
        # rotate: start after the last key used so load spreads over all keys
        last = st.get("last_key", {}).get(self.provider, -1)
        order = ks[last + 1:] + ks[:last + 1] if ks else []
        return [k for k in order if parked.get(k[-8:], 0) < now]

    def _mark(self, key):
        ks = self.store.get().get("keys", {}).get(self.provider, [])
        if key in ks:
            i = ks.index(key); self.store.update(lambda s: s.setdefault("last_key", {}).__setitem__(self.provider, i))

    def park(self, key, why, cool=6 * 3600):
        def upd(st):
            st.setdefault("parked", {})[key[-8:]] = time.time() + cool
            st.setdefault("key_log", []).append([int(time.time()), self.provider, key[-4:], str(why)[:160]])
            st["key_log"] = st["key_log"][-60:]
        self.store.update(upd)

    def call(self, fn):
        last = None
        ks = self.keys()
        if not ks: raise NoKeys(f"Belum ada API key {self.provider} yang aktif (⚙️ Pengaturan → 🔑).")
        for k in ks:
            try:
                r = fn(k); self._mark(k); return r
            except KeyExhausted as e:
                self.park(k, e); last = e
        raise NoKeys(f"Semua API key {self.provider} habis/ditolak. {last or ''}")


def cek_error(r, name):
    txt = r.text[:300]
    low = txt.lower()
    if r.status_code in (401, 402, 403, 429) or any(w in low for w in ("quota", "credits", "balance", "exhausted", "locked")):
        raise KeyExhausted(f"{name} {r.status_code} {txt}")
    raise RuntimeError(f"{name} {r.status_code}: {txt}")
