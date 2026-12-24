"""Incremental analytical store. Immutable Parquet + conditional manifest."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from time import time
from index import unpack, utc

HERE = Path(__file__).parent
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


def encode(store, keys):
    with TemporaryDirectory() as folder, db() as con:
        path = Path(folder) / "facts.parquet"
        con.execute(SCHEMA)
        records = [fact for k in keys for fact in flatten(k, store.read(k)[0])]
        con.executemany("INSERT INTO facts VALUES (?,?,?,?,?,?,?)", records)
        con.execute("COPY facts TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(path)])
        return path.read_bytes()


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
    with TemporaryDirectory() as folder, db() as con:
        files = []
        for i, group in enumerate(book["batches"]):
            path = Path(folder) / f"part{i}.parquet"
            path.write_bytes(store.fetch(group["file"])[0])
            files.append(str(path))
        if files:
            con.read_parquet(files).create_view("facts")
        else:
            con.execute(SCHEMA)
        result = {"events": book["events"], "parts": len(files)}
        for name, sql in zip(("summary", "starts", "words", "slots"), QUERIES):
            cur = con.execute(sql)
            headers = [c[0] for c in cur.description]
            result[name] = [dict(zip(headers, row)) for row in cur.fetchall()]
        result["summary"] = {k: v or 0 for k, v in result["summary"][0].items()}
        return result
