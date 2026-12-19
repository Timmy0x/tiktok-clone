"""For You ordering: engagement beats age, old clips decay."""


def test_fresh_engagement_outranks_stale_popular(client, db, seed):
    from tests.conftest import make_video

    # an old clip with lots of views, and a fresh one with a few likes
    old = make_video(db, seed["alice"], "old popular", views=5000,
                     created_at="2026-01-01 00:00:00")
    fresh = make_video(db, seed["bob"], "fresh", views=10)
    for uid in (seed["alice"], seed["bob"]):
        db.execute("INSERT INTO likes (user_id, video_id) VALUES (?, ?)", (uid, fresh))
    db.commit()

    ids = [v["id"] for v in client.get("/api/feed").get_json()["videos"]]
    assert fresh in ids and old in ids
    assert ids.index(fresh) < ids.index(old)


def test_hidden_and_removed_never_surface(client, db, seed):
    from tests.conftest import make_video

    hidden = make_video(db, seed["alice"], "hidden clip", status="hidden")
    removed = make_video(db, seed["alice"], "removed clip", status="removed")
    ids = [v["id"] for v in client.get("/api/feed").get_json()["videos"]]
    assert hidden not in ids and removed not in ids
    assert client.get(f"/api/videos/{hidden}").status_code == 404
