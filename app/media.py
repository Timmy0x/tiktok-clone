"""Video intake: validation, probing, thumbnails, optional 720p transcode."""
import json
import subprocess
import uuid
from pathlib import Path

from flask import current_app


class MediaError(Exception):
    pass


def check_limits(info: dict, path: Path) -> None:
    """Reject clips that are too long or too big, and delete the file."""
    max_seconds = current_app.config.get("MAX_VIDEO_SECONDS", 180)
    max_mb = current_app.config.get("MAX_VIDEO_MB", 100)

    duration = info.get("duration") or 0
    if duration > max_seconds:
        path.unlink(missing_ok=True)
        raise MediaError(
            f"That clip is {duration:.0f}s long. Keep it under {max_seconds}s."
        )

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > max_mb:
        path.unlink(missing_ok=True)
        raise MediaError(
            f"That clip is {size_mb:.0f} MB. Keep it under {max_mb} MB."
        )


def allowed(filename: str) -> bool:
    ext = Path(filename).suffix.lower().lstrip(".")
    return ext in current_app.config["ALLOWED_VIDEO_EXT"]


def new_name(ext: str) -> str:
    return f"{uuid.uuid4().hex}.{ext.lstrip('.').lower()}"


def probe(path: Path) -> dict:
    """Duration and dimensions via ffprobe. Returns zeros if ffprobe is absent."""
    cmd = [
        current_app.config["FFPROBE"], "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "json", str(path),
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=60, check=True).stdout
        data = json.loads(out or b"{}")
    except (subprocess.SubprocessError, FileNotFoundError, json.JSONDecodeError):
        return {"duration": 0.0, "width": 0, "height": 0}

    stream = (data.get("streams") or [{}])[0]
    try:
        duration = float((data.get("format") or {}).get("duration") or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    return {
        "duration": round(duration, 2),
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
    }


def thumbnail(source: Path, out_dir: Path) -> str | None:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{source.stem}.jpg"
    cmd = [
        current_app.config["FFMPEG"], "-y", "-ss", "0.5", "-i", str(source),
        "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "3", str(target),
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=120, check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        return None
    return target.name if target.exists() else None


def transcode(source: Path) -> Path:
    """Re-encode to a web-safe 720p H.264 mp4. Falls back to the original."""
    if not current_app.config.get("TRANSCODE", True):
        return source
    target = source.with_name(f"{source.stem}-web.mp4")
    cmd = [
        current_app.config["FFMPEG"], "-y", "-i", str(source),
        "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(target),
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=600, check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        return source
    if target.exists() and target.stat().st_size > 0:
        source.unlink(missing_ok=True)
        return target
    return source


def save_upload(file_storage) -> dict:
    """Persist an uploaded video and return the fields the videos table needs."""
    if not file_storage or not file_storage.filename:
        raise MediaError("Choose a video file.")
    if not allowed(file_storage.filename):
        raise MediaError("That file type isn't supported. Use mp4, webm, mov or m4v.")

    upload_dir = Path(current_app.config["UPLOAD_DIR"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(file_storage.filename).suffix.lstrip(".").lower()
    name = new_name(ext)
    dest = upload_dir / name
    file_storage.save(dest)

    if dest.stat().st_size == 0:
        dest.unlink(missing_ok=True)
        raise MediaError("That file was empty.")

    max_mb = current_app.config.get("MAX_VIDEO_MB", 200)
    if max_mb and dest.stat().st_size > max_mb * 1024 * 1024:
        dest.unlink(missing_ok=True)
        raise MediaError(f"That file is over the {max_mb} MB limit.")

    # Check length before transcoding so an hour-long clip is rejected cheaply.
    max_seconds = current_app.config.get("MAX_VIDEO_SECONDS", 180)
    if max_seconds:
        length = probe(dest)["duration"]
        if length > max_seconds:
            dest.unlink(missing_ok=True)
            raise MediaError(f"Videos can be at most {max_seconds} seconds long.")

    final = transcode(dest)
    info = probe(final)
    check_limits(info, final)
    thumb = thumbnail(final, upload_dir / "thumbs")

    return {
        "file_path": final.name,
        "thumb_path": thumb,
        "duration": info["duration"],
        "width": info["width"],
        "height": info["height"],
    }
