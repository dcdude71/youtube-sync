"""Themes service: learns each Piped user's viewing themes every night and serves them.

  GET  /themes             the user's themes, each with suggested videos (Piped login in Authorization)
  POST /themes/{id}/hide   hide a theme; the next best one takes its place
  POST /themes/unhide      show every hidden theme again

Reads watch history from Piped's database, asks the Piped backend for video details and searches, and
a local Ollama model for theme names. Keeps its own results in a small SQLite file.
"""

import json
import logging
import os
import re
import signal
import sys
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg

import themes

# Empty: connect with the standard PGHOST, PGUSER, PGPASSWORD and PGDATABASE variables, which need no escaping
DATABASE_URL = os.environ.get("DATABASE_URL", "")
PIPED_API = os.environ.get("PIPED_API", "http://piped:8080").rstrip("/")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma3:4b")
DATA = os.environ.get("DATA_DIR", "/data")
RUN_AT = os.environ.get("RUN_AT", "04:00")
PORT = int(os.environ.get("PORT", "8000"))
SPARES = 4  # themes prepared beyond MAX_THEMES, shown when the user hides one
SUGGESTIONS = 20

log = logging.getLogger("themes")
run_lock = threading.Lock()
_embedder = None


def store():
    db = sqlite3.connect(os.path.join(DATA, "themes.db"))
    db.executescript("""
        CREATE TABLE IF NOT EXISTS results (user_id INTEGER PRIMARY KEY, themes TEXT NOT NULL, updated INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS hidden (user_id INTEGER NOT NULL, theme_id TEXT NOT NULL, name TEXT,
                                           centroid TEXT, hidden_at INTEGER NOT NULL, PRIMARY KEY (user_id, theme_id));
        CREATE TABLE IF NOT EXISTS video_meta (video_id TEXT PRIMARY KEY, data TEXT NOT NULL);
    """)
    return db


def user_for(token):
    if not token:
        return None
    with psycopg.connect(DATABASE_URL) as pg:
        row = pg.execute("SELECT id FROM users WHERE session_id = %s", (token,)).fetchone()
    return row[0] if row else None


def history(pg, user_id):
    rows = pg.execute("""SELECT video_id, title, uploader_name, uploader_url, duration, current_time_s, watched_at
                         FROM watch_history WHERE user_id = %s AND NOT deleted""", (user_id,)).fetchall()
    return [themes.Watched(r[0], r[1] or "", r[2] or "", r[3] or "", float(r[4] or 0), float(r[5] or 0), int(r[6]))
            for r in rows]


def enrich(db, videos):
    """Category, tags and description for each video, from the Piped backend, kept for good in video_meta."""
    for v in videos:
        row = db.execute("SELECT data FROM video_meta WHERE video_id = ?", (v.video_id,)).fetchone()
        if row:
            data = json.loads(row[0])
        else:
            try:
                d = themes.requests.get(f"{PIPED_API}/streams/{v.video_id}", timeout=60).json()
                if d.get("error"):
                    continue  # try again next night
                data = {k: d.get(k) for k in ("category", "tags", "description")}
            except Exception:
                continue
            db.execute("INSERT OR REPLACE INTO video_meta VALUES (?, ?)", (v.video_id, json.dumps(data)))
            db.commit()
            time.sleep(0.5)
        v.category = data.get("category") or ""
        v.tags = data.get("tags") or []
        v.description = themes.clean_description(data.get("description") or "")


def hidden_for(db, user_id):
    return [{"id": r[0], "name": r[1], "centroid": json.loads(r[2]) if r[2] else None}
            for r in db.execute("SELECT theme_id, name, centroid FROM hidden WHERE user_id = ?", (user_id,))]


def refresh_user(db, pg, user_id):
    global _embedder
    videos = history(pg, user_id)
    enrich(db, videos)
    if _embedder is None:
        _embedder = themes.load_embedder()
    hidden = hidden_for(db, user_id)
    candidates = [t for t in themes.find_themes(videos, embedder=_embedder) if not themes.is_hidden(t, hidden)]
    chosen = candidates[:themes.MAX_THEMES + SPARES]
    if OLLAMA_URL:
        themes.name_with_llm(chosen, OLLAMA_URL, OLLAMA_MODEL)
    watched = {v.video_id for v in videos}
    for t in chosen:
        try:
            t["suggestions"] = themes.suggest(PIPED_API, t["query"], watched, count=SUGGESTIONS)
        except Exception as e:
            log.warning("search failed for %r: %s", t["query"], e)
            t["suggestions"] = []
    chosen = [t for t in chosen if t["suggestions"]]
    db.execute("INSERT OR REPLACE INTO results VALUES (?, ?, ?)",
               (user_id, json.dumps(chosen), int(time.time() * 1000)))
    db.commit()
    log.info("user %s: %d videos, %d themes", user_id, len(videos), len(chosen))


def refresh(user_ids=None):
    with run_lock:
        db = store()
        try:
            with psycopg.connect(DATABASE_URL) as pg:
                if user_ids is None:
                    user_ids = [r[0] for r in pg.execute(
                        "SELECT DISTINCT user_id FROM watch_history WHERE NOT deleted")]
                for user_id in user_ids:
                    try:
                        refresh_user(db, pg, user_id)
                    except Exception:
                        log.exception("user %s failed", user_id)
        finally:
            db.close()


def refresh_soon(user_id):
    def run():
        try:
            refresh([user_id])
        except Exception:
            log.exception("refresh for user %s failed", user_id)
    threading.Thread(target=run, daemon=True).start()


def visible(db, user_id):
    row = db.execute("SELECT themes, updated FROM results WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return None, []
    hidden = hidden_for(db, user_id)
    shown = [t for t in json.loads(row[0]) if not themes.is_hidden(t, hidden)][:themes.MAX_THEMES]
    return row[1], shown


def public(theme):
    return {"id": theme["id"], "name": theme["name"], "query": theme["query"], "category": theme["category"],
            "channels": theme["channels"][:5], "watchedCount": len(theme["video_ids"]),
            "videos": theme["suggestions"]}


def safe_refresh():
    try:
        refresh()
    except Exception:
        log.exception("run failed; next try at %s", RUN_AT)


def nightly():
    hour, minute = (int(x) for x in RUN_AT.split(":"))
    db = store()
    last = db.execute("SELECT max(updated) FROM results").fetchone()[0]
    db.close()
    if not last or time.time() * 1000 - last > 20 * 3600 * 1000:
        safe_refresh()
    while True:
        now = datetime.now()
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)
        time.sleep((next_run - now).total_seconds())
        safe_refresh()


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body=None):
        data = json.dumps(body if body is not None else {}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def _user(self):
        user_id = user_for(self.headers.get("Authorization"))
        if user_id is None:
            self._send(401, {"error": "Log in to Piped to see your themes"})
        return user_id

    def _list(self, db, user_id):
        updated, shown = visible(db, user_id)
        hidden = db.execute("SELECT count(*) FROM hidden WHERE user_id = ?", (user_id,)).fetchone()[0]
        self._send(200, {"updated": updated, "pending": updated is None or (not shown and run_lock.locked()),
                         "hiddenCount": hidden, "themes": [public(t) for t in shown]})

    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/")
        if path == "/themes/health":
            return self._send(200, {"ok": True})
        if path != "/themes":
            return self._send(404, {"error": "not found"})
        user_id = self._user()
        if user_id is None:
            return
        db = store()
        try:
            if db.execute("SELECT 1 FROM results WHERE user_id = ?", (user_id,)).fetchone() is None \
                    and not run_lock.locked():
                refresh_soon(user_id)  # first visit before the nightly run: build them now
            self._list(db, user_id)
        finally:
            db.close()

    def do_POST(self):
        path = self.path.split("?")[0].rstrip("/")
        hide = re.fullmatch(r"/themes/([0-9a-f]{12})/hide", path)
        if not hide and path != "/themes/unhide":
            return self._send(404, {"error": "not found"})
        user_id = self._user()
        if user_id is None:
            return
        db = store()
        try:
            if hide:
                row = db.execute("SELECT themes FROM results WHERE user_id = ?", (user_id,)).fetchone()
                theme = next((t for t in json.loads(row[0]) if t["id"] == hide.group(1)), None) if row else None
                if theme is None:
                    return self._send(404, {"error": "no such theme"})
                db.execute("INSERT OR REPLACE INTO hidden VALUES (?, ?, ?, ?, ?)", (
                    user_id, theme["id"], theme["name"], json.dumps(theme["centroid"]), int(time.time() * 1000)))
                db.commit()
                if len(visible(db, user_id)[1]) < themes.MAX_THEMES:
                    refresh_soon(user_id)  # out of spares: prepare more
            else:
                db.execute("DELETE FROM hidden WHERE user_id = ?", (user_id,))
                db.commit()
                refresh_soon(user_id)  # hidden themes were left out of the last run
            self._list(db, user_id)
        finally:
            db.close()

    def log_message(self, fmt, *args):
        pass


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.makedirs(DATA, exist_ok=True)
    store().close()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    threading.Thread(target=nightly, daemon=True).start()
    log.info("listening on %d", PORT)
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
