import pytest

from app import create_app
from config import TestConfig


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    with app.app_context():
        from app.db import get_db

        yield get_db()


def make_user(db, username, password="password123", admin=False):
    from werkzeug.security import generate_password_hash

    cur = db.execute(
        "INSERT INTO users (username, password_hash, display_name, is_admin) VALUES (?, ?, ?, ?)",
        (username, generate_password_hash(password), username, int(admin)),
    )
    db.commit()
    return cur.lastrowid


def make_video(db, user_id, caption="clip", views=0, status="live", created_at=None):
    cur = db.execute(
        """INSERT INTO videos (user_id, caption, file_path, views, status, created_at)
           VALUES (?, ?, ?, ?, ?, COALESCE(?, datetime('now')))""",
        (user_id, caption, "clip.mp4", views, status, created_at),
    )
    db.commit()
    return cur.lastrowid


@pytest.fixture()
def seed(db):
    alice = make_user(db, "alice")
    bob = make_user(db, "bob")
    v1 = make_video(db, alice, "first clip", views=10)
    v2 = make_video(db, bob, "second clip", views=3)
    return {"alice": alice, "bob": bob, "v1": v1, "v2": v2}
