"""Feed queries and the For You scoring.

Score = engagement / age-decay, so a brand-new clip with a few likes can
outrank an old popular one. Decay half-life is 48 hours.
"""
from flask import current_app

from .db import query

VIDEO_COLUMNS = """
    v.id, v.caption, v.file_path, v.thumb_path, v.duration, v.width, v.height,
    v.views, v.created_at, v.source, v.source_url, v.user_id,
    u.username, u.display_name, u.avatar_url,
    (SELECT COUNT(*) FROM likes l WHERE l.video_id = v.id) AS like_count,
    (SELECT COUNT(*) FROM comments c WHERE c.video_id = v.id AND c.status = 'live') AS comment_count
"""

SCORE_EXPR = """
    (v.views * 0.2
     + (SELECT COUNT(*) FROM likes l WHERE l.video_id = v.id) * 3.0
     + (SELECT COUNT(*) FROM comments c WHERE c.video_id = v.id AND c.status = 'live') * 5.0)
    / (1.0 + (julianday('now') - julianday(v.created_at)) * 24.0 / 48.0)
"""


def for_you(limit: int, offset: int, viewer_id=None):
    sql = f"""
        SELECT {VIDEO_COLUMNS}, {SCORE_EXPR} AS score
        FROM videos v JOIN users u ON u.id = v.user_id
        WHERE v.status = 'live'
        ORDER BY score DESC, v.id DESC
        LIMIT ? OFFSET ?
    """
    rows = query(sql, (limit, offset))
    return [_decorate(r, viewer_id) for r in rows]


def following(limit: int, offset: int, viewer_id):
    if viewer_id is None:
        return []
    sql = f"""
        SELECT {VIDEO_COLUMNS}
        FROM videos v JOIN users u ON u.id = v.user_id
        WHERE v.status = 'live'
          AND v.user_id IN (SELECT followee_id FROM follows WHERE follower_id = ?)
        ORDER BY v.created_at DESC, v.id DESC
        LIMIT ? OFFSET ?
    """
    rows = query(sql, (viewer_id, limit, offset))
    return [_decorate(r, viewer_id) for r in rows]


def by_user(user_id: int, limit: int, offset: int, viewer_id=None):
    sql = f"""
        SELECT {VIDEO_COLUMNS}
        FROM videos v JOIN users u ON u.id = v.user_id
        WHERE v.status = 'live' AND v.user_id = ?
        ORDER BY v.created_at DESC, v.id DESC
        LIMIT ? OFFSET ?
    """
    return [_decorate(r, viewer_id) for r in query(sql, (user_id, limit, offset))]


def by_id(video_id: int, viewer_id=None):
    sql = f"""
        SELECT {VIDEO_COLUMNS}
        FROM videos v JOIN users u ON u.id = v.user_id
        WHERE v.id = ? AND v.status = 'live'
    """
    row = query(sql, (video_id,), one=True)
    return _decorate(row, viewer_id) if row else None


def _decorate(row, viewer_id):
    data = dict(row)
    data["liked"] = False
    data["following_author"] = False
    if viewer_id:
        data["liked"] = bool(
            query("SELECT 1 FROM likes WHERE user_id = ? AND video_id = ?",
                  (viewer_id, data["id"]), one=True)
        )
        data["following_author"] = bool(
            query("SELECT 1 FROM follows WHERE follower_id = ? AND followee_id = ?",
                  (viewer_id, data["user_id"]), one=True)
        )
    return data
