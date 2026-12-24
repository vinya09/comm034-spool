"""A cache reservation and a completed profile share one conditional row."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import secrets
import threading
import time
import zlib
from copydesk import analyse


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pack(values):
    return zlib.compress(json.dumps(values, ensure_ascii=False).encode(), 3)


def unpack(payload):
    return json.loads(zlib.decompress(payload))


class Memory:
    def __init__(self):
        self.rows = {}
        self.files = {}
        self.lock = threading.Lock()

    def read(self, key):
        with self.lock:
            return self.rows.get(key, ({}, None))

    def write(self, key, row, tag):
        with self.lock:
            if self.rows.get(key, ({}, None))[1] != tag:
                return False
            self.rows[key] = (row, secrets.token_hex(8))
            return True

    def finished(self):
        with self.lock:
            return [k for k, (r, _) in self.rows.items() if r["Ready"]]

    def fetch(self, path):
        with self.lock:
            return self.files.get(path, (None, None))

    def put(self, path, body, tag=None):
        with self.lock:
            if self.files.get(path, (None, None))[1] != tag:
                return False
            self.files[path] = body, secrets.token_hex(8)
            return True


def resolve(store, raw, name):
    key = sha256(raw).hexdigest()
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        row, tag = store.read(key)
        if row.get("Ready"):
            return key, unpack(row["Body"]), "Cached"
        if row.get("Until", 0) > time.time():
            time.sleep(.08)
            continue
        claim = dict(Ready=False, Until=time.time()+40, Owner=secrets.token_hex(16))
        if not store.write(key, claim, tag):
            continue
        row, tag = store.read(key)
        if row.get("Owner") != claim["Owner"]:
            continue
        try:
            result = analyse(raw)
            payload = pack(result)
            if len(payload) > 60000:
                raise ValueError("Profile exceeds storage limits.")
        except ValueError:
            store.write(key, dict(Ready=False, Until=0.), tag)
            raise
        final = dict(Ready=True, Body=payload, Original=name, Saved=utc(), Size=len(raw))
        if store.write(key, final, tag):
            return key, result, "New"
    raise TimeoutError("This script is busy. Retry shortly.")
