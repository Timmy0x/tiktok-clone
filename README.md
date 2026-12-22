# Loop — a TikTok-style video feed

A small Flask + SQLite app: a snap-scrolling vertical feed, likes, comments,
follows, search, uploads with thumbnails and 720p transcodes, and a moderation
queue. Videos can also be pulled in from RSS3.

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set SECRET_KEY; leave the rest as-is to start
python run.py                 # http://127.0.0.1:5000
```

The database (`data/app.db`) and uploads (`data/uploads/`) are created on
first start. `ffmpeg`/`ffprobe` on your PATH are used for thumbnails and
transcoding; without them uploads still work, just without a poster frame.

## Make yourself an admin

Register an account in the browser, then either:

- set `ADMIN_USERS=yourusername` in `.env` and restart, or
- flip the flag in SQLite: `sqlite3 data/app.db "UPDATE users SET is_admin=1 WHERE username='yourusername'"`

The moderation panel lives at `/admin` — open reports, hide/restore/remove
videos, remove comments, and trigger an RSS3 import.

## Upload limits

- `MAX_UPLOAD_MB` (default 200) — hard cap on the request body.
- `MAX_VIDEO_MB` (default 100) and `MAX_VIDEO_SECONDS` (default 180) — per-clip
  caps checked after probing; the file is deleted and the upload rejected if
  it's over.

## Tests

```bash
python -m pytest -q
```

## Deploying

The app is Flask + SQLite with a local uploads folder, so it needs a host with
a **persistent disk** (Render, Fly.io, Railway, a VPS). Point `DATABASE` and
`UPLOAD_DIR` at that disk, set a real `SECRET_KEY`, and serve it with
`gunicorn -w 4 'app:create_app()'` (add `gunicorn` to your requirements on the
host). Set `SESSION_COOKIE_SECURE=1` once you're on HTTPS.

## Layout

```
app/
  __init__.py     app factory, error pages, security headers
  auth.py         register / login / logout, CSRF, admin guard
  feed.py         feed pages + JSON API (feed, like, view, comments)
  videos.py       upload, media serving, permalink, report, delete
  users.py        profiles, follow/unfollow
  search.py       search page + API
  ranking.py      For You scoring, following feed, lookups
  media.py        upload validation, probe, thumbnail, transcode
  ingest.py       RSS3 import (CLI: flask ingest-rss3)
  admin.py        moderation queue
  schema.sql      SQLite schema
  static/         CSS + feed client JS
  templates/      Jinja templates
tests/            pytest suite
```
