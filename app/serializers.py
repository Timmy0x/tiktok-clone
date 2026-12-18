"""Row -> JSON for the feed API."""
from flask import url_for


def video_json(v: dict) -> dict:
    if v.get("source") == "rss3" and v.get("source_url"):
        url = v["source_url"]
    else:
        url = url_for("videos.media", filename=v["file_path"])

    thumb = None
    if v.get("thumb_path"):
        thumb = url_for("videos.media", filename=f"thumbs/{v['thumb_path']}")

    return {
        "id": v["id"],
        "caption": v["caption"],
        "url": url,
        "thumb": thumb,
        "duration": v.get("duration") or 0,
        "width": v.get("width") or 0,
        "height": v.get("height") or 0,
        "views": v.get("views") or 0,
        "likes": v.get("like_count") or 0,
        "comments": v.get("comment_count") or 0,
        "liked": bool(v.get("liked")),
        "following": bool(v.get("following_author")),
        "created_at": v.get("created_at"),
        "source": v.get("source"),
        "source_url": v.get("source_url"),
        "author": {
            "id": v["user_id"],
            "username": v["username"],
            "display_name": v.get("display_name") or v["username"],
            "avatar": v.get("avatar_url"),
        },
    }
