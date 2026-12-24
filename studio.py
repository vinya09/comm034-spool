"""One HTTP event per script. The browser queues up to four in parallel."""
from pathlib import Path
import os
from time import perf_counter
from flask import Flask, request, render_template, jsonify
from werkzeug.utils import secure_filename
from index import Memory, resolve
from shelf import report, transfer

LIMIT = 1024 * 1024
OPTIONS = ("words", "starts", "lengths")


def make_store():
    if "SPOOL_ACCOUNT" not in os.environ:
        return Memory()
    from storage import Storage
    return Storage(os.environ["SPOOL_ACCOUNT"], os.environ["SPOOL_EDITOR"])


def app_for(store):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = LIMIT + 24576
    app.json.sort_keys = False

    @app.after_request
    def protect(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        return response

    @app.errorhandler(413)
    def oversized(_):
        return jsonify(error="Each file can be at most 1 MiB."), 413

    @app.errorhandler(TimeoutError)
    def wait(error):
        return jsonify(error=str(error)), 429

    @app.get("/")
    def home():
        return render_template("desk.html", archive=False)

    @app.get("/archive")
    def archive():
        return render_template("desk.html", archive=True)

    @app.get("/health")
    def health():
        return dict(engine=type(store).__name__, build=os.getenv("SPOOL_BUILD", "local"))

    @app.get("/examples")
    def examples():
        return jsonify({p.name:p.read_text(encoding="utf8") for p in
                        sorted((Path(app.root_path)/"air").glob("*.txt"))})

    @app.post("/api/cue")
    def cue():
        started = perf_counter()
        chosen = set(request.form.getlist("check"))
        if not chosen or chosen.difference(OPTIONS):
            return jsonify(error="Pick one or more available checks."), 400
        files = request.files.getlist("script")
        if len(files) != 1 or not (files[0].filename or "").lower().endswith(".txt"):
            return jsonify(error="Send one .txt script per request."), 400
        raw = files[0].read(LIMIT+1)
        if len(raw) > LIMIT:
            return oversized(None)
        try:
            key, data, status = resolve(store, raw, secure_filename(files[0].filename)[:120])
        except ValueError:
            return jsonify(error="Use nonempty UTF-8 plain text with ordinary words."), 422
        return jsonify(digest=key, source=status, tokens=data["tokens"],
                       lines=data["lines"], checks={k:data[k] for k in OPTIONS if k in chosen},
                       ms=round(1000*(perf_counter()-started), 2))

    @app.post("/api/publish")
    def publish():
        if request.headers.get("X-Spool") != "desk":
            return jsonify(error="Use the archive button."), 403
        return jsonify(transfer(store, "Button"))

    @app.get("/api/archive")
    def results():
        return jsonify(report(store))

    return app


if __name__ == "__main__":
    from threading import Thread, Event
    store = Memory()

    def schedule():
        while not Event().wait(max(10, int(os.getenv("REHEARSAL_SECONDS", "28800")))):
            transfer(store, "Local timer")
    Thread(target=schedule, daemon=True).start()
    app_for(store).run(port=5079, threaded=True, use_reloader=False)
