# Loop

A small TikTok-style short-video app: Flask + SQLite on the server, a
snap-scrolling vanilla-JS feed in the browser, ffmpeg for thumbnails and
optional 720p transcoding.

## Features

- Vertical snap feed with infinite scroll (skeleton card while the next page loads)
- For You ranking (engagement with age decay) and a Following feed
- Likes, comments, follows, view counts (one per viewer per video)
- Notifications for likes, comments and new followers, with an unread badge
- Uploads with size and length caps, thumbnails, optional H.264 transcode
- Search, profiles, reporting, and an admin moderation panel
- Optional RSS3 ingest (`flask ingest-rss3`)

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then set SECRET_KEY
flask --app run.py run --debug
```

Open http://127.0.0.1:5000 and register an account. ffmpeg/ffprobe must be on
`PATH` for thumbnails and transcoding; without them uploads still save but get
no thumbnail and zeroed dimensions.

## Configuration

All settings live in `config.py` and read from the environment (see
`.env.example`):

| Variable | Default | What it does |
| --- | --- | --- |
| `SECRET_KEY` | dev-only key | Session signing. Set a long random value in production. |
| `DATABASE` | `data/app.db` | SQLite file path. |
| `UPLOAD_DIR` | `data/uploads` | Where videos and `thumbs/` go. |
| `MAX_UPLOAD_MB` | `200` | Hard request body cap (Flask `MAX_CONTENT_LENGTH`). |
| `MAX_VIDEO_MB` | `200` | Per-file size cap checked after saving. |
| `MAX_VIDEO_SECONDS` | `180` | Length cap checked with ffprobe before transcoding. |
| `TRANSCODE` | `true` | Set `false` to keep uploads as-is. |
| `SESSION_COOKIE_SECURE` | `false` | Set `true` behind HTTPS. |
| `ADMIN_USERS` | empty | Comma-separated usernames allowed into `/admin`. |
| `RSS3_ADDRESSES` | two demo addresses | Wallets pulled in by `flask ingest-rss3`. |

## Tests

```bash
python3 -m pytest -q
```

28 tests cover the feed API, likes, comments, follows, view dedupe, CSRF,
notifications, and the upload caps. The suite uses an in-memory database and
skips transcoding.

## Production

```bash
gunicorn -w 4 -b 127.0.0.1:8000 'app:create_app()'
```

Put it behind a TLS-terminating reverse proxy (nginx, Caddy), set
`SESSION_COOKIE_SECURE=true` and a real `SECRET_KEY`, and keep `data/` on a
persistent volume. SQLite runs in WAL mode; a single host with a few workers is
the intended scale.

## Layout

```
app/
  __init__.py        app factory, error handlers, security headers
  schema.sql         tables and indexes (applied on first request)
  db.py              per-request SQLite connection, query/execute helpers
  auth.py            register/login/logout, CSRF, login_required
  feed.py            feed pages + JSON API, likes, comments, views
  ranking.py         For You / Following / by-user queries
  videos.py          upload, media serving, watch page, delete, report
  users.py           profiles and follow/unfollow
  notifications.py   notification rows, bell count, read API
  search.py          search page
  admin.py           moderation panel
  ingest.py          RSS3 import CLI command
  media.py           ffprobe/ffmpeg helpers, upload validation
  serializers.py     row -> JSON shapes
  templates/         Jinja templates (base, feed, video, profile, ...)
  static/            core.css, app.js (shared), feed.js (feed client)
tests/               pytest suite
config.py            Config and TestConfig
run.py               development entrypoint
```
