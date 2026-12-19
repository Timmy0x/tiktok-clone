"""Pull video posts from RSS3 into the local feed.

Kept from the original app, but defensive: one malformed note can no longer
take down the whole run, and every note is deduped by its source id.
"""
import click
import requests
from flask import current_app

from .db import execute, query

SYSTEM_USERNAME = "rss3"
TIMEOUT = 20


class IngestError(Exception):
    pass


def _system_user_id() -> int:
    row = query("SELECT id FROM users WHERE username = ?", (SYSTEM_USERNAME,), one=True)
    if row:
        return row["id"]
    # Unusable password hash: this account can never be logged into.
    return execute(
        "INSERT INTO users (username, password_hash, display_name, bio) VALUES (?, ?, ?, ?)",
        (SYSTEM_USERNAME, "!", "RSS3", "Video posts pulled from RSS3."),
    )


def fetch_notes(addresses=None, limit: int = 100) -> list[dict]:
    addresses = addresses or current_app.config["RSS3_ADDRESSES"]
    payload = {
        "limit": limit,
        "refresh": False,
        "include_poap": False,
        "ignore_contract": False,
        "count_only": False,
        "query_status": False,
        "address": addresses,
    }
    try:
        resp = requests.post(
            current_app.config["RSS3_ENDPOINT"],
            json=payload,
            headers={"accept": "application/json", "content-type": "application/json"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise IngestError(f"RSS3 request failed: {exc}") from exc

    notes = data.get("result")
    if not isinstance(notes, list):
        raise IngestError("RSS3 returned no usable result list.")
    return notes


def _extract(note: dict) -> dict | None:
    """Pull the fields we need out of one note, or None if it isn't a video."""
    try:
        action = (note.get("actions") or [{}])[0]
        meta = action.get("metadata") or {}
        media = meta.get("media") or []
        if not media:
            return None
        first = media[0] or {}
        if "video/" not in str(first.get("mime_type", "")):
            return None
        url = first.get("address")
        if not url:
            return None
        author = meta.get("author") or []
        return {
            "source_id": str(note.get("id") or url),
            "url": url,
            "author": author[1] if len(author) > 1 else "unknown",
            "caption": (meta.get("body") or "")[:2200],
            "created_at": note.get("created_at") or None,
        }
    except (AttributeError, IndexError, TypeError):
        return None


def ingest_rss3(addresses=None, limit: int = 100) -> int:
    notes = fetch_notes(addresses, limit)
    uid = _system_user_id()
    added = 0

    for note in notes:
        item = _extract(note)
        if not item:
            continue
        if query("SELECT 1 FROM videos WHERE source_id = ?", (item["source_id"],), one=True):
            continue
        execute(
            """INSERT INTO videos (user_id, caption, file_path, source, source_url, source_id, created_at)
               VALUES (?, ?, ?, 'rss3', ?, ?, COALESCE(?, datetime('now')))""",
            (uid, item["caption"], "", item["url"], item["source_id"], item["created_at"]),
        )
        added += 1

    return added


def init_app(app):
    @app.cli.command("ingest-rss3")
    @click.option("--limit", default=100, help="How many notes to request.")
    def ingest_command(limit):
        """Import video posts from RSS3."""
        try:
            count = ingest_rss3(limit=limit)
        except IngestError as exc:
            click.echo(f"Failed: {exc}")
            raise SystemExit(1)
        click.echo(f"Imported {count} new video(s).")
