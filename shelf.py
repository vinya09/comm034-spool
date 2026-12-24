"""Incremental analytical store. Immutable Parquet + conditional manifest."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from time import time
import os
import sys
import subprocess
from importlib.util import find_spec
from index import unpack, utc

HERE = Path(__file__).resolve().parent
SCHEMA = (HERE / "tables.sql").read_text()
QUERIES = [q.strip() for q in (HERE / "report.sql").read_text(encoding="utf8").split(";")
           if q.strip()]


def db():
    import duckdb
    return duckdb.connect(config={"threads": 1, "memory_limit": "160MB",
                                  "allow_unsigned_extensions": False})


def manifest(store):
    body, tag = store.fetch("manifest.json")
    return (json.loads(body) if body else {"batches": [], "events": []}), tag


def flatten(key, row):
    data = unpack(row["Body"])
    yield (key, "script", "", data["tokens"], row["Saved"], row["Size"], row["Original"])
    for kind, values in (("word", data["words"]), ("start", data["starts"]),
                         ("length", data["lengths"]["distribution"])):
        for label, hits in values:
            yield (key, kind, str(label), hits, None, None, None)


def run_sql(store, folder, action):
    # Native extension state must not leak between Functions invocations.
    # Use the same installed wheel in a fresh interpreter and a writable home.
    packages = str(Path(find_spec("duckdb").origin).resolve().parents[1])
    child = {k: os.environ[k] for k in ("PATH", "SystemRoot", "LD_LIBRARY_PATH")
             if k in os.environ}
    child.update(HOME=folder, TMPDIR=folder, TEMP=folder, TMP=folder,
                 OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    worker = ("import sys;sys.path[:0]=sys.argv[1:3];"
              "from shelf import process;process(sys.argv[3])")
    call = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", worker,
                           str(HERE), packages, action], cwd=folder,
                          env=child, timeout=45, capture_output=True)
    if call.returncode:
        failure = {"action": action, "exit": call.returncode}
        error = call.stderr.decode("utf8", errors="replace")
        # Only library initialisation can be reported verbatim. Never log data.
        if "in db" in error:
            failure["import"] = error[-1300:]
        else:
            failure["type"] = error.splitlines()[-1].split(":")[0][:40] if error else ""
        if hasattr(store, "shelf"):
            store.shelf.upload_blob(name="diagnostics/worker.json",
                                    data=json.dumps(failure).encode(), overwrite=True)
        raise RuntimeError("Archive worker failed", failure)


def encode(store, keys):
    with TemporaryDirectory() as folder:
        records = [fact for k in keys for fact in flatten(k, store.read(k)[0])]
        (Path(folder) / "rows.json").write_text(json.dumps(records), encoding="utf8")
        run_sql(store, folder, "write")
        return (Path(folder) / "facts.parquet").read_bytes()


def transfer(store, via):
    for _ in range(4):
        book, tag = manifest(store)
        last = book["events"][:1]
        if via == "Button" and last and time()-last[0]["epoch"] < 8:
            raise TimeoutError("A transfer just ran. Wait eight seconds and try again.")
        seen = {k for chunk in book["batches"] for k in chunk["keys"]}
        keys = sorted(set(store.finished()) - seen)[:80]
        if keys:
            batch = encode(store, keys)
            name = "parts/" + sha256(batch).hexdigest() + ".parquet"
            store.put(name, batch)  # Equal names already hold these exact bytes.
            book["batches"].append(dict(file=name, keys=keys))
        event = dict(utc=utc(), via=via, added=len(keys), total=len(seen)+len(keys),
                     epoch=int(time()))
        book["events"] = [event] + book["events"][:19]
        if store.put("manifest.json", json.dumps(book).encode(), tag):
            return event
    raise TimeoutError("The catalogue changed. Please retry.")


def report(store):
    book, _ = manifest(store)
    with TemporaryDirectory() as folder:
        for i, group in enumerate(book["batches"]):
            path = Path(folder) / f"part{i}.parquet"
            path.write_bytes(store.fetch(group["file"])[0])
        run_sql(store, folder, "read")
        result = json.loads((Path(folder) / "summary.json").read_text(encoding="utf8"))
        return dict(events=book["events"], parts=len(book["batches"]), **result)


def process(action):
    with db() as con:
        if action == "write":
            con.execute(SCHEMA)
            records = json.loads(Path("rows.json").read_text(encoding="utf8"))
            con.executemany("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", records)
            con.execute("COPY facts TO 'facts.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
            return
        files = [str(p) for p in Path.cwd().glob("part*.parquet")]
        if files:
            con.read_parquet(files).create_view("facts")
        else:
            con.execute(SCHEMA)
        result = {}
        for name, sql in zip(("summary", "starts", "words", "slots"), QUERIES):
            cur = con.execute(sql)
            headers = [c[0] for c in cur.description]
            result[name] = [dict(zip(headers, row)) for row in cur.fetchall()]
        result["summary"] = {k: v or 0 for k, v in result["summary"][0].items()}
        Path("summary.json").write_text(json.dumps(result), encoding="utf8")
