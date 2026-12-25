"""Notifications: likes, comments and new followers.

Rows are written as a side effect of the action that caused them, and read
back for the bell in the header and the /notifications page.
"""
from flask import (Blueprint, g, jsonify, redirect, render_template, request,
                   session, url_for)

from .db import execute, query

bp = Blueprint("notifications", __name__)


def notify(user_id: int, actor_id: int, kind: str, video_id=None, comment_id=None):
    """Record an event for user_id. Never notifies someone about themselves.

    The acting user's id is recorded in the session so the notification can
    be attributed even when the actor's own row is gone (deleted account).
    """
    if not user_id or user_id == actor_id:
        return
    actor_username = session.get("username") or ""
    execute(
        """INSERT INTO notifications (user_id, actor_id, kind, video_id, comment_id, actor_username)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (user_id, actor_id, kind, video_id, comment_id, actor_username),
    )


def unread_count(user_id: int) -> int:
    row = query(
        "SELECT COUNT(*) AS n FROM notifications WHERE user_id = ? AND read_at IS NULL",
        (user_id,), one=True,
    )
    return row["n"] if row else 0


def _rows(user_id: int, limit: int = 50):
    return query(
        """SELECT n.id, n.kind, n.video_id, n.comment_id, n.read_at, n.created_at,
                  COALESCE(u.username, n.actor_username, 'someone') AS actor_username,
                  u.display_name AS actor_name,
                  u.avatar_url AS actor_avatar,
                  v.caption AS video_caption, v.thumb_path AS video_thumb,
                  c.body AS comment_body
           FROM notifications n
           LEFT JOIN users u ON u.id = n.actor_id
           LEFT JOIN videos v ON v.id = n.video_id
           LEFT JOIN comments c ON c.id = n.comment_id
           WHERE n.user_id = ?
           ORDER BY n.created_at DESC, n.id DESC
           LIMIT ?""",
        (user_id, limit),
    )


def _serialize(row) -> dict:
    return {
        "id": row["id"],
        "kind": row["kind"],
        "actor": {
            "username": row["actor_username"],
            "display_name": row["actor_name"] or row["actor_username"],
            "avatar": row["actor_avatar"],
        },
        "video_id": row["video_id"],
        "comment_id": row["comment_id"],
        "comment": row["comment_body"],
        "video_caption": row["video_caption"],
        "read": row["read_at"] is not None,
        "created_at": row["created_at"],
    }


@bp.get("/notifications")
def page():
    if g.user is None:
        return redirect(url_for("auth.login", next=request.path))
    rows = _rows(g.user["id"])
    return render_template(
        "notifications.html",
        notifications=[_serialize(r) for r in rows],
        unread=unread_count(g.user["id"]),
    )


@bp.get("/api/notifications")
def api_list():
    if g.user is None:
        return jsonify(error="Log in to see notifications."), 401
    rows = _rows(g.user["id"])
    return jsonify(
        notifications=[_serialize(r) for r in rows],
        unread=unread_count(g.user["id"]),
    )


@bp.post("/api/notifications/read")
def api_read():
    """Mark everything read. Body {"id": n} marks just one."""
    if g.user is None:
        return jsonify(error="Log in to see notifications."), 401
    payload = request.get_json(silent=True) or {}
    nid = payload.get("id")
    if nid is not None:
        execute(
            "UPDATE notifications SET read_at = datetime('now') "
            "WHERE id = ? AND user_id = ? AND read_at IS NULL",
            (nid, g.user["id"]),
        )
    else:
        execute(
            "UPDATE notifications SET read_at = datetime('now') "
            "WHERE user_id = ? AND read_at IS NULL",
            (g.user["id"],),
        )
    return jsonify(unread=unread_count(g.user["id"]))
