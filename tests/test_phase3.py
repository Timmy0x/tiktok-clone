"""Phase 3: upload limits, moderation flow, view dedupe."""
import io

import pytest

from tests.conftest import make_user, make_video


def csrf(client):
    client.get("/login")
    with client.session_transaction() as sess:
        return sess["csrf_token"]


def login(client, username, password="password123"):
    token = csrf(client)
    client.post("/login", data={"username": username, "password": password, "csrf_token": token})


def auth(client):
    return {"X-CSRF-Token": csrf(client)}


def test_upload_rejects_oversized_duration(client, app, seed, monkeypatch):
    login(client, "alice")
    monkeypatch.setattr("app.media.probe", lambda p: {"duration": 999.0, "width": 720, "height": 1280})
    data = {"video": (io.BytesIO(b"not-a-real-video"), "clip.mp4"), "caption": "too long"}
    r = client.post("/upload", data=data, content_type="multipart/form-data",
                    headers=auth(client))
    assert r.status_code == 400
    assert b"180 seconds long" in r.data


def test_upload_rejects_oversized_file(client, app, seed, monkeypatch):
    login(client, "alice")
    monkeypatch.setattr("app.media.probe", lambda p: {"duration": 5.0, "width": 720, "height": 1280})
    app.config["MAX_VIDEO_MB"] = 0
    data = {"video": (io.BytesIO(b"x" * 2048), "clip.mp4"), "caption": "too big"}
    r = client.post("/upload", data=data, content_type="multipart/form-data",
                    headers=auth(client))
    assert r.status_code == 400
    assert b"MB" in r.data


def test_upload_accepts_small_clip(client, app, seed, monkeypatch):
    login(client, "alice")
    monkeypatch.setattr("app.media.probe", lambda p: {"duration": 12.0, "width": 720, "height": 1280})
    data = {"video": (io.BytesIO(b"x" * 2048), "clip.mp4"), "caption": "fine"}
    r = client.post("/upload", data=data, content_type="multipart/form-data",
                    headers=auth(client))
    assert r.status_code == 302
    assert b"fine" in client.get("/").data


def test_admin_flow_hides_and_restores(client, app, seed, db):
    admin_id = make_user(db, "mod", admin=True)
    login(client, "mod")
    headers = auth(client)

    # report a video, then it shows in the queue
    client.post(f"/v/{seed['v1']}/report", data={"reason": "spam", "csrf_token": headers["X-CSRF-Token"]})
    page = client.get("/admin/")
    assert page.status_code == 200
    assert b"spam" in page.data

    # hide it: gone from the feed, still in admin
    r = client.post(f"/admin/videos/{seed['v1']}/hide", headers=headers)
    assert r.status_code == 302
    assert "first clip" not in client.get("/").get_data(as_text=True)
    assert b"hidden" in client.get("/admin/").data.lower()

    # restore it: back in the feed
    client.post(f"/admin/videos/{seed['v1']}/restore", headers=headers)
    assert "first clip" in client.get("/").get_data(as_text=True)


def test_admin_requires_admin(client, seed, db):
    login(client, "bob")
    assert client.get("/admin/").status_code == 403


def test_view_count_survives_cleared_cookie(client, seed):
    """A fresh session for the same viewer must not count the view twice."""
    headers = auth(client)
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": True}
    with client.session_transaction() as sess:
        sess.pop("seen", None)   # the hint is gone, the viewer key stays
    headers = auth(client)
    assert client.post(f"/api/videos/{seed['v1']}/view", headers=headers).get_json() == {"counted": False}
    v = client.get(f"/api/videos/{seed['v1']}").get_json()["video"]
    assert v["views"] == 11
