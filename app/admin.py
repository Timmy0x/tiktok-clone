"""Moderation: the report queue, hiding content, and triggering an import."""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from .auth import admin_required
from .db import execute, query

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("/")
@admin_required
def index():
    reports = query(
        """SELECT r.*, v.caption, v.file_path, v.status AS video_status,
                  u.username AS reporter
           FROM reports r
           LEFT JOIN videos v ON v.id = r.video_id
           LEFT JOIN users u ON u.id = r.reporter_id
           WHERE r.status = 'open'
           ORDER BY r.created_at DESC LIMIT 100"""
    )
    counts = query(
        """SELECT
             (SELECT COUNT(*) FROM videos WHERE status = 'live') AS live_videos,
             (SELECT COUNT(*) FROM videos WHERE status = 'hidden') AS hidden_videos,
             (SELECT COUNT(*) FROM users) AS users,
             (SELECT COUNT(*) FROM reports WHERE status = 'open') AS open_reports""",
        one=True,
    )
    return render_template("admin.html", reports=reports, counts=dict(counts))


@bp.post("/videos/<int:video_id>/<action>")
@admin_required
def moderate_video(video_id, action):
    if action not in {"hide", "restore", "remove"}:
        abort(400)
    status = {"hide": "hidden", "restore": "live", "remove": "removed"}[action]
    execute("UPDATE videos SET status = ? WHERE id = ?", (status, video_id))
    execute("UPDATE reports SET status = 'resolved' WHERE video_id = ? AND status = 'open'",
            (video_id,))
    flash(f"Video {status}.", "ok")
    return redirect(url_for("admin.index"))


@bp.post("/reports/<int:report_id>/dismiss")
@admin_required
def dismiss(report_id):
    execute("UPDATE reports SET status = 'dismissed' WHERE id = ?", (report_id,))
    return redirect(url_for("admin.index"))


@bp.post("/comments/<int:comment_id>/remove")
@admin_required
def remove_comment(comment_id):
    execute("UPDATE comments SET status = 'removed' WHERE id = ?", (comment_id,))
    flash("Comment removed.", "ok")
    return redirect(url_for("admin.index"))


@bp.post("/ingest")
@admin_required
def run_ingest():
    from .ingest import ingest_rss3

    try:
        added = ingest_rss3()
        flash(f"Imported {added} new video(s).", "ok")
    except Exception as exc:  # noqa: BLE001 - surface the reason, don't 500
        flash(f"Import failed: {exc}", "error")
    return redirect(url_for("admin.index"))
