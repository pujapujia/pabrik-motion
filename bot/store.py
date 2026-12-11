"""Tiny JSON store with a lock (settings, accounts, history)."""
import json, os, threading, copy

_LOCK = threading.RLock()


class Store:
    def __init__(self, path, default=None):
        self.path = path; self.default = default or {}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path): self._write(copy.deepcopy(self.default))

    def _write(self, d):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f: json.dump(d, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)
        try: os.chmod(self.path, 0o600)
        except Exception: pass

    def get(self):
        with _LOCK:
            try: d = json.load(open(self.path))
            except Exception: d = {}
            for k, v in self.default.items():
                if k not in d: d[k] = copy.deepcopy(v)
            return d

    def update(self, fn):
        with _LOCK:
            d = self.get(); r = fn(d); self._write(d); return r
