"""Feed API, likes, comments, follows, views."""


def csrf(client):
    """GET a page first: the CSRF token is minted on the first request."""
    client.get("/login")
    with client.session_transaction() as sess:
        return sess["csrf_token"]


def login(client, username, password="password123"):
    token = csrf(client)
    r = client.post("/login", data={"username": username, "password": password, "csrf_token": token})
    assert r.status_code in (302, 200)
    return r


def auth(client):
    return {"X-CSRF-Token": csrf(client)}


def test_feed_api_pages(client, seed):
    r = client.get("/api/feed?limit=1")
    data = r.get_json()
    assert len(data["videos"]) == 1
    assert data["has_more"] is True
    assert data["offset"] == 1

    r2 = client.get("/api/feed?limit=1&offset=1")
    assert len(r2.get_json()["videos"]) == 1


def test_feed_api_bad_limit_is_not_a_500(client, seed):
    assert client.get("/api/feed?limit=abc").status_code == 200


def test_like_requires_login(client, seed):
    r = client.post(f"/api/videos/{seed['v1']}/like")
    assert r.status_code == 401


def test_like_toggles(client, seed, app):
    login(client, "bob")
    headers = auth(client)
    r = client.post(f"/api/videos/{seed['v1']}/like", headers=headers)
    assert r.get_json() == {"liked": True, "likes": 1}
    r = client.post(f"/api/videos/{seed['v1']}/like", headers=headers)
    assert r.get_json() == {"liked": False, "likes": 0}


def test_like_missing_video_404(client, seed):
    login(client, "bob")
    r = client.post("/api/videos/999/like", headers=auth(client))
    assert r.status_code == 404


def test_comment_roundtrip(client, seed):
    login(client, "bob")
    r = client.post(
        f"/api/videos/{seed['v1']}/comments",
        json={"body": "nice one"},
        headers=auth(client),
    )
    assert r.status_code == 201
    assert r.get_json()["comment"]["body"] == "nice one"

    listing = client.get(f"/api/videos/{seed['v1']}/comments").get_json()
    assert [c["body"] for c in listing["comments"]] == ["nice one"]


def test_comment_rejects_empty_and_long(client, seed):
    login(client, "bob")
    headers = auth(client)
    assert client.post(f"/api/videos/{seed['v1']}/comments", json={"body": "  "}, headers=headers).status_code == 400
    assert client.post(f"/api/videos/{seed['v1']}/comments", json={"body": "x" * 501}, headers=headers).status_code == 400


def test_comment_requires_login(client, seed):
    r = client.post(f"/api/videos/{seed['v1']}/comments", json={"body": "hi"})
    assert r.status_code == 401


def test_follow_toggles_and_feeds(client, seed):
    login(client, "bob")
    headers = auth(client)
    r = client.post("/api/users/alice/follow", headers=headers)
    assert r.get_json() == {"following": True, "followers": 1}

    following = client.get("/api/feed?mode=following").get_json()["videos"]
    assert [v["caption"] for v in following] == ["first clip"]

    r = client.post("/api/users/alice/follow", headers=headers)
    assert r.get_json() == {"following": False, "followers": 0}


def test_cannot_follow_self(client, seed):
    login(client, "alice")
    r = client.post("/api/users/alice/follow", headers=auth(client))
    assert r.status_code == 400


def test_view_counted_once_per_session(client, seed):
    headers = auth(client)
    r = client.post(f"/api/videos/{seed['v1']}/view", headers=headers)
    assert r.get_json() == {"counted": True}
    r = client.post(f"/api/videos/{seed['v1']}/view", headers=headers)
    assert r.get_json() == {"counted": False}
    v = client.get(f"/api/videos/{seed['v1']}").get_json()["video"]
    assert v["views"] == 11


def test_csrf_required_for_posts(client, seed):
    login(client, "bob")
    r = client.post(f"/api/videos/{seed['v1']}/like")
    assert r.status_code == 400
