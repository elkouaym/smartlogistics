"""SmartLogistics — delivery operations platform for cash-on-delivery couriers.

Flask application factory. Layers: api (controllers) → services (use cases) →
domain (pure rules) / repositories (SQL) → SQLite.
"""

from __future__ import annotations

import logging

from flask import Flask

from .config import Config

__version__ = "0.1.0"


def create_app(config: Config | None = None) -> Flask:
    cfg = config or Config.from_env()
    app = Flask(__name__, static_folder=None)
    app.config["SL"] = cfg
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB: CSV imports and JSON bodies
    app.json.sort_keys = False  # type: ignore[attr-defined]
    app.json.ensure_ascii = False  # type: ignore[attr-defined]  # French text as UTF-8, not \u escapes

    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from . import db
    from .api import api_bp
    from .auth import register_auth_hooks
    from .errors import register_error_handlers
    from .security import LoginRateLimiter
    from .web import register_security_headers, web_bp

    db.init_app(app)
    app.extensions["sl_login_limiter"] = LoginRateLimiter(cfg.login_max_attempts, cfg.login_window_seconds)
    register_error_handlers(app)
    register_auth_hooks(app)
    app.register_blueprint(api_bp)
    app.register_blueprint(web_bp)
    register_security_headers(app)
    return app
