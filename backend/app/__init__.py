from flask import Flask
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix
from app.config import Config
from app.db import init_db
from app.routes import (
    auth_bp,
    characters_bp,
    costume_bp,
    director_bp,
    emotion_bp,
    health_bp,
    production_bp,
    projects_bp,
    props_bp,
    relationships_bp,
    reports_bp,
    scene_analysis_bp,
    screenplay_bp,
    story_bp,
    tts_bp,
    vfx_bp,
)


def create_app(config_class=Config) -> Flask:
    """Create and configure the Scriptoria Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    init_db(app.config.get("DB_URI_OR_PATH") or app.config["SQLITE_DB_PATH"])
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(story_bp)
    app.register_blueprint(screenplay_bp)
    app.register_blueprint(characters_bp)
    app.register_blueprint(scene_analysis_bp)
    app.register_blueprint(production_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(vfx_bp)
    app.register_blueprint(tts_bp)
    app.register_blueprint(director_bp)
    app.register_blueprint(emotion_bp)
    app.register_blueprint(relationships_bp)
    app.register_blueprint(costume_bp)
    app.register_blueprint(props_bp)

    return app
