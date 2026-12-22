"""The feed: server-rendered shell plus a JSON endpoint the client pages through."""
import secrets

from flask import (Blueprint, g, jsonify, render_template, request, session)

from .db import execute, get_db, query
from .ranking import by_id, following, for_you
from .serializers import video_json

bp = Blueprint("feed", __name__)


@bp.route("/")
def index():
    rows = for_you(8, 0, g.user["id"] if g.user else None)
    return render_template("feed.html", mode="foryou", videos=[video_json(r) for r in rows])


@bp.route("/following")
def following_page():
    rows = following(8, 0, g.user["id"] if g.user else None)
    return render_template("feed.html", mode="following", videos=[video_json(r) for r in rows])


@bp.route("/api/feed")
def api_feed():
    mode = request.args.get("mode", "foryou")
    try:
        offset = max(0, int(request.args.get("offset", 0)))
    except ValueError:
        offset = 0
    try:
        limit = min(20, max(1, int(request.args.get("limit", 8))))
    except ValueError:
        limit = 8

    viewer = g.user["id"] if g.user else None
    if mode == "following":
        rows = following(limit, offset, viewer)
    else:
        rows = for_you(limit, offset, viewer)

    return jsonify(videos=[video_json(r) for r in rows], offset=offset + len(rows),
                   has_more=len(rows) == limit)


@bp.post("/api/videos/<int:video_id>/like")
def like(video_id):
    if g.user is None:
        return jsonify(error="Log in to like videos."), 401

    existing = query("SELECT 1 FROM likes WHERE user_id = ? AND video_id = ?",
                     (g.user["id"], video_id), one=True)
    if existing:
        execute("DELETE FROM likes WHERE user_id = ? AND video_id = ?", (g.user["id"], video_id))
        liked = False
    else:
        if not query("SELECT 1 FROM videos WHERE id = ? AND status = 'live'", (video_id,), one=True):
            return jsonify(error="Video not found."), 404
        execute("INSERT INTO likes (user_id, video_id) VALUES (?, ?)", (g.user["id"], video_id))
        liked = True

    count = query("SELECT COUNT(*) AS n FROM likes WHERE video_id = ?", (video_id,), one=True)["n"]
    return jsonify(liked=liked, likes=count)


@bp.post("/api/videos/<int:video_id>/view")
def view(video_id):
    """Count a view once per session per video.

    The `views` table is the source of truth: the session cookie is only a
    hint, so a cleared cookie or a fresh tab can't inflate the count.
    """
    if not query("SELECT 1 FROM videos WHERE id = ? AND status = 'live'", (video_id,), one=True):
        return jsonify(error="Video not found."), 404

    # The key is minted once per browser session and kept in the cookie, so
    # clearing the "seen" hint (or opening a new tab) can't double-count.
    viewer_key = session.get("viewer_key")
    if not viewer_key:
        viewer_key = secrets.token_urlsafe(16)
        session["viewer_key"] = viewer_key
    # run the insert and read its rowcount: execute() only returns lastrowid
    cur = get_db().execute(
        "INSERT OR IGNORE INTO views (video_id, viewer_key) VALUES (?, ?)",
        (video_id, viewer_key),
    )
    fresh = cur.rowcount > 0
    cur.close()
    get_db().commit()
    if not fresh:
        return jsonify(counted=False)

    execute("UPDATE videos SET views = views + 1 WHERE id = ?", (video_id,))
    seen = session.get("seen") or []
    if video_id not in seen:
        seen.append(video_id)
        session["seen"] = seen[-500:]
    return jsonify(counted=True)


@bp.get("/api/videos/<int:video_id>/comments")
def comments(video_id):
    rows = query(
        """SELECT c.id, c.body, c.created_at, u.username, u.display_name, u.avatar_url
           FROM comments c JOIN users u ON u.id = c.user_id
           WHERE c.video_id = ? AND c.status = 'live'
           ORDER BY c.created_at DESC LIMIT 100""",
        (video_id,),
    )
    return jsonify(comments=[dict(r) for r in rows])


@bp.post("/api/videos/<int:video_id>/comments")
def add_comment(video_id):
    if g.user is None:
        return jsonify(error="Log in to comment."), 401

    body = (request.json or {}).get("body", "").strip() if request.is_json else ""
    limit = 500
    if not body:
        return jsonify(error="Say something first."), 400
    if len(body) > limit:
        return jsonify(error=f"Comments max out at {limit} characters."), 400
    if not query("SELECT 1 FROM videos WHERE id = ? AND status = 'live'", (video_id,), one=True):
        return jsonify(error="Video not found."), 404

    cid = execute("INSERT INTO comments (video_id, user_id, body) VALUES (?, ?, ?)",
                  (video_id, g.user["id"], body))
    row = query(
        """SELECT c.id, c.body, c.created_at, u.username, u.display_name, u.avatar_url
           FROM comments c JOIN users u ON u.id = c.user_id WHERE c.id = ?""",
        (cid,), one=True,
    )
    count = query("SELECT COUNT(*) AS n FROM comments WHERE video_id = ? AND status = 'live'",
                  (video_id,), one=True)["n"]
    return jsonify(comment=dict(row), comments=count), 201


@bp.get("/api/videos/<int:video_id>")
def one(video_id):
    v = by_id(video_id, g.user["id"] if g.user else None)
    if not v:
        return jsonify(error="Video not found."), 404
    return jsonify(video=video_json(v))
