"""SQLite access: one connection per request, schema bootstrapped on first use."""
import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = current_app.config["DATABASE"]
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # An in-memory database lives as long as its connection, so keep one
        # connection for the whole app instead of one per request.
        conn = current_app.extensions.get("db_conn")
        if conn is None:
            conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            if path != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL")
            if path == ":memory:":
                current_app.extensions["db_conn"] = conn
        g.db = conn
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None and current_app.config["DATABASE"] != ":memory:":
        db.close()


def init_db():
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))
    db.commit()


def query(sql: str, args=(), one: bool = False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql: str, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    last = cur.lastrowid
    cur.close()
    return last


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
        if app.config["DATABASE"] == ":memory:":
            app.extensions["db_conn"] = g.db
