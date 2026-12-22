"""Configuration, read from the environment with sane defaults."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [part.strip() for part in raw.split(",") if part.strip()]


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-key")

    DATABASE = os.environ.get("DATABASE", str(BASE_DIR / "data" / "app.db"))
    UPLOAD_DIR = os.environ.get("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads"))

    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "200")) * 1024 * 1024
    MAX_VIDEO_MB = int(os.environ.get("MAX_VIDEO_MB", "100"))
    MAX_VIDEO_SECONDS = int(os.environ.get("MAX_VIDEO_SECONDS", "180"))
    ALLOWED_VIDEO_EXT = {"mp4", "webm", "mov", "m4v"}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)

    PER_PAGE = 8
    MAX_COMMENT_LEN = 500
    MAX_CAPTION_LEN = 2200

    FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
    FFPROBE = os.environ.get("FFPROBE", "ffprobe")
    TRANSCODE = _env_bool("TRANSCODE", True)

    ADMIN_USERS = {u.lower() for u in _env_list("ADMIN_USERS")}
    RSS3_ADDRESSES = _env_list(
        "RSS3_ADDRESSES",
        "0x0c74073f910a809e87d21830cbf86790fc8ca072,0x518f688265970cea7a5d83e3a2793be4211e88b9",
    )
    RSS3_ENDPOINT = os.environ.get("RSS3_ENDPOINT", "https://api.rss3.io/v1/notes")


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-key"
    DATABASE = ":memory:"
    UPLOAD_DIR = "/tmp/tiktok-clone-test-uploads"
    TRANSCODE = False
    WTF_CSRF = False
