"""Profiles and follow/unfollow."""
from flask import (Blueprint, abort, g, jsonify, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import execute, query
from .notifications import notify
from .ranking import by_user

bp = Blueprint("users", __name__)


def _get_user(username: str):
    row = query("SELECT * FROM users WHERE lower(username) = lower(?)", (username,), one=True)
    if not row:
        abort(404)
    return row


@bp.get("/@<username>")
def profile(username):
    user = _get_user(username)
    viewer = g.user["id"] if g.user else None

    stats = query(
        """SELECT
             (SELECT COUNT(*) FROM videos WHERE user_id = ? AND status = 'live') AS videos,
             (SELECT COUNT(*) FROM follows WHERE followee_id = ?) AS followers,
             (SELECT COUNT(*) FROM follows WHERE follower_id = ?) AS following,
             (SELECT COALESCE(SUM(views), 0) FROM videos WHERE user_id = ? AND status = 'live') AS views,
             (SELECT COALESCE(SUM(l.views), 0) FROM likes l JOIN videos v ON v.id = l.video_id
                WHERE v.user_id = ? AND v.status = 'live') AS likes""",
        (user["id"],) * 5, one=True,
    )
    is_following = bool(viewer and query(
        "SELECT 1 FROM follows WHERE follower_id = ? AND followee_id = ?",
        (viewer, user["id"]), one=True))

    return render_template(
        "profile.html", profile=user, stats=dict(stats), is_following=is_following,
        videos=by_user(user["id"], 24, 0, viewer),
    )


@bp.post("/api/users/<username>/follow")
@login_required
def follow(username):
    target = _get_user(username)
    if target["id"] == g.user["id"]:
        return jsonify(error="You can't follow yourself."), 400

    existing = query("SELECT 1 FROM follows WHERE follower_id = ? AND followee_id = ?",
                     (g.user["id"], target["id"]), one=True)
    if existing:
        execute("DELETE FROM follows WHERE follower_id = ? AND followee_id = ?",
                (g.user["id"], target["id"]))
        following = False
    else:
        execute("INSERT INTO follows (follower_id, followee_id) VALUES (?, ?)",
                (g.user["id"], target["id"]))
        following = True
        notify(target["id"], g.user["id"], "follow")

    count = query("SELECT COUNT(*) AS n FROM follows WHERE followee_id = ?",
                  (target["id"],), one=True)["n"]
    return jsonify(following=following, followers=count)
