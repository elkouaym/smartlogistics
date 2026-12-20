"""Serves the built React application (frontend/dist) and sets security headers."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, Flask, Response, current_app, send_from_directory

web_bp = Blueprint("web", __name__)

_CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

_NOT_BUILT = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>SmartLogistics</title></head>
<body><p>Interface non construite. Lancez <code>npm run build</code> dans <code>frontend/</code>.
L'API reste disponible sous <code>/api/v1</code>.</p></body></html>"""


def _dist() -> Path:
    return Path(current_app.config["SL"].frontend_dist)


@web_bp.get("/", defaults={"path": ""})
@web_bp.get("/<path:path>")
def spa(path: str) -> Response:
    dist = _dist()
    if path.startswith("api/"):
        from werkzeug.exceptions import NotFound

        raise NotFound()
    if path and (dist / path).is_file():
        response = send_from_directory(dist, path)
        if path.startswith("assets/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
    index = dist / "index.html"
    if not index.is_file():
        return Response(_NOT_BUILT, status=503, mimetype="text/html")
    response = send_from_directory(dist, "index.html")
    response.headers["Cache-Control"] = "no-cache"
    return response


def register_security_headers(app: Flask) -> None:
    @app.after_request
    def _headers(response: Response) -> Response:
        response.headers.setdefault("Content-Security-Policy", _CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if app.config["SL"].cookie_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response
