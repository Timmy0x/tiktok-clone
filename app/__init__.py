"""Application factory."""
import os
from pathlib import Path

from flask import Flask, g, jsonify, render_template, session

from config import Config
from . import db


def create_app(config_object=None) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_object or Config)

    Path(app.config["UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)

    from . import auth, feed, videos, users, search, admin, ingest, notifications

    app.register_blueprint(auth.bp)
    app.register_blueprint(feed.bp)
    app.register_blueprint(videos.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(search.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(notifications.bp)
    ingest.init_app(app)

    @app.context_processor
    def inject_globals():
        user = g.get("user")
        unread = 0
        if user is not None:
            from .notifications import unread_count
            unread = unread_count(user["id"])
        return {
            "current_user": user,
            "csrf_token": session.get("csrf_token", ""),
            "unread_notifications": unread,
        }

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def handle_error(err):
        code = getattr(err, "code", 500)
        if _wants_json():
            return jsonify(error=getattr(err, "description", "error")), code
        return render_template("error.html", code=code, message=getattr(err, "description", "")), code

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return resp

    return app


def _wants_json() -> bool:
    from flask import request

    return request.path.startswith("/api/") or request.accept_mimetypes.best == "application/json"
