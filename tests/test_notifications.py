"""Notifications: created by likes, comments and follows; read via the API."""
import io

from tests.test_api import auth, login


def _notifs(client):
    return client.get("/api/notifications").get_json()


def logout(client):
    """POST /logout needs the CSRF token of the current session."""
    client.post("/logout", headers=auth(client))


def test_like_notifies_author_not_liker(client, seed):
    login(client, "bob")
    client.post(f"/api/videos/{seed['v1']}/like", headers=auth(client))

    logout(client)
    login(client, "alice")
    data = _notifs(client)
    assert data["unread"] == 1
    assert [n["kind"] for n in data["notifications"]] == ["like"]
    assert data["notifications"][0]["actor"]["username"] == "bob"

    # The liker gets nothing for their own action.
    logout(client)
    login(client, "bob")
    assert _notifs(client)["notifications"] == []


def test_comment_notifies_with_body(client, seed):
    login(client, "bob")
    client.post(
        f"/api/videos/{seed['v1']}/comments",
        json={"body": "great clip"},
        headers=auth(client),
    )
    logout(client)
    login(client, "alice")
    n = _notifs(client)["notifications"][0]
    assert n["kind"] == "comment"
    assert n["comment"] == "great clip"
    assert n["video_id"] == seed["v1"]


def test_follow_notifies_and_unfollow_does_not(client, seed):
    login(client, "bob")
    headers = auth(client)
    client.post("/api/users/alice/follow", headers=headers)
    client.post("/api/users/alice/follow", headers=headers)  # unfollow

    logout(client)
    login(client, "alice")
    kinds = [n["kind"] for n in _notifs(client)["notifications"]]
    assert kinds == ["follow"]


def test_mark_one_read_then_all(client, seed):
    login(client, "bob")
    headers = auth(client)
    client.post(f"/api/videos/{seed['v1']}/like", headers=headers)
    client.post(f"/api/videos/{seed['v1']}/comments", json={"body": "hi"}, headers=headers)

    logout(client)
    login(client, "alice")
    headers = auth(client)
    data = _notifs(client)
    assert data["unread"] == 2
    first = data["notifications"][0]["id"]

    r = client.post("/api/notifications/read", json={"id": first}, headers=headers)
    assert r.get_json() == {"unread": 1}

    r = client.post("/api/notifications/read", json={}, headers=headers)
    assert r.get_json() == {"unread": 0}
    assert all(n["read"] for n in _notifs(client)["notifications"])


def test_notifications_require_login(client, seed):
    assert client.get("/api/notifications").status_code == 401
    assert client.post("/api/notifications/read", json={}).status_code == 401
    r = client.get("/notifications")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_notifications_page_renders(client, seed):
    login(client, "bob")
    client.post(f"/api/videos/{seed['v1']}/like", headers=auth(client))

    logout(client)
    login(client, "alice")
    html = client.get("/notifications").get_data(as_text=True)
    assert "bob" in html and "liked your video" in html


def test_view_dedupe_survives_new_session(client, seed, app):
    """A fresh cookie jar is a new guest, but the same logged-in user counts once."""
    login(client, "bob")
    headers = auth(client)
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": True}
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": False}

    # Log out and back in: still the same user, still not counted twice.
    client.post("/logout", headers=auth(client))
    login(client, "bob")
    headers = auth(client)
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": False}

    v = client.get(f"/api/videos/{seed['v1']}").get_json()["video"]
    assert v["views"] == 11


def test_guest_views_counted_once_per_cookie(client, seed):
    headers = auth(client)
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": True}
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": False}

    fresh = client.application.test_client()
    fresh_headers = auth(fresh)
    assert fresh.post(f"/api/videos/{seed['v1']}/view", headers=fresh_headers).get_json() == {"counted": True}


def test_upload_rejects_too_long_video(client, seed, app, monkeypatch):
    """Duration cap is checked before transcoding."""
    from app import media

    login(client, "bob")
    headers = auth(client)
    monkeypatch.setattr(media, "probe", lambda path: {"duration": 999.0, "width": 1280, "height": 720})

    r = client.post(
        "/upload",
        data={"caption": "long one", "video": (io.BytesIO(b"fake video bytes"), "long.mp4")},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r.status_code == 400
    assert b"seconds" in r.data


def test_upload_rejects_too_big_video(client, seed, app, monkeypatch):
    from app import media

    login(client, "bob")
    headers = auth(client)
    monkeypatch.setattr(media, "probe", lambda path: {"duration": 5.0, "width": 1280, "height": 720})
    app.config["MAX_VIDEO_MB"] = 0.000001  # ~1 byte

    r = client.post(
        "/upload",
        data={"caption": "big one", "video": (io.BytesIO(b"x" * 2048), "big.mp4")},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r.status_code == 400
    assert b"MB limit" in r.data
