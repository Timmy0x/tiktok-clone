"""Search across captions and usernames."""
from flask import Blueprint, g, render_template, request

from .db import query
from .ranking import VIDEO_COLUMNS, _decorate

bp = Blueprint("search", __name__)


@bp.get("/search")
def results():
    q = (request.args.get("q") or "").strip()[:100]
    viewer = g.user["id"] if g.user else None
    videos, people = [], []

    if q:
        like = f"%{q}%"
        rows = query(
            f"""SELECT {VIDEO_COLUMNS}
                FROM videos v JOIN users u ON u.id = v.user_id
                WHERE v.status = 'live' AND (v.caption LIKE ? OR u.username LIKE ?)
                ORDER BY v.created_at DESC LIMIT 30""",
            (like, like),
        )
        videos = [_decorate(r, viewer) for r in rows]
        people = query(
            """SELECT id, username, display_name, avatar_url,
                      (SELECT COUNT(*) FROM follows f WHERE f.followee_id = users.id) AS followers
               FROM users WHERE username LIKE ? OR display_name LIKE ?
               ORDER BY followers DESC LIMIT 20""",
            (like, like),
        )

    return render_template("search.html", q=q, videos=videos, people=people)
