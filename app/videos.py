"""Uploading, serving media, and a single-video permalink."""
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, send_from_directory, url_for)

from .auth import login_required
from .db import execute, query
from .media import MediaError, save_upload
from .ranking import by_id
from .serializers import video_json

bp = Blueprint("videos", __name__)


@bp.get("/media/<path:filename>")
def media(filename):
    root = Path(current_app.config["UPLOAD_DIR"])
    return send_from_directory(root, filename, conditional=True, max_age=86400 * 30)


@bp.route("/upload", methods=("GET", "POST"))
@login_required
def upload():
    if request.method == "POST":
        caption = (request.form.get("caption") or "").strip()[: current_app.config["MAX_CAPTION_LEN"]]
        try:
            info = save_upload(request.files.get("video"))
        except MediaError as exc:
            flash(str(exc), "error")
            return render_template("upload.html"), 400

        vid = execute(
            """INSERT INTO videos (user_id, caption, file_path, thumb_path, duration, width, height)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (g.user["id"], caption, info["file_path"], info["thumb_path"],
             info["duration"], info["width"], info["height"]),
        )
        return redirect(url_for("videos.watch", video_id=vid))

    return render_template("upload.html")


@bp.get("/v/<int:video_id>")
def watch(video_id):
    v = by_id(video_id, g.user["id"] if g.user else None)
    if not v:
        abort(404)
    return render_template("video.html", video=video_json(v))


@bp.post("/v/<int:video_id>/delete")
@login_required
def delete(video_id):
    row = query("SELECT * FROM videos WHERE id = ?", (video_id,), one=True)
    if not row:
        abort(404)
    if row["user_id"] != g.user["id"] and not g.user["is_admin"]:
        abort(403)

    execute("UPDATE videos SET status = 'removed' WHERE id = ?", (video_id,))
    flash("Video removed.", "ok")
    return redirect(url_for("users.profile", username=g.user["username"]))


@bp.post("/v/<int:video_id>/report")
@login_required
def report(video_id):
    reason = (request.form.get("reason") or "unspecified").strip()[:200]
    if not query("SELECT 1 FROM videos WHERE id = ?", (video_id,), one=True):
        abort(404)
    execute("INSERT INTO reports (video_id, reporter_id, reason) VALUES (?, ?, ?)",
            (video_id, g.user["id"], reason))
    flash("Reported. Thanks — a moderator will take a look.", "ok")
    return redirect(url_for("videos.watch", video_id=video_id))
