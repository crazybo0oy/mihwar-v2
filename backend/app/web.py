"""Serves the frontend from the backend itself, for running MIHWAR without Docker/Nginx.

Enabled only when MIHWAR_FRONTEND_DIR is set. It reproduces what deployment/nginx does for the
static files: the same security headers, no caching of HTML, no dotfiles, and "/" -> /index.html.
"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

# Kept identical to deployment/nginx/security-headers.conf.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
        "connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
    "Strict-Transport-Security": "max-age=31536000",
}
STATIC_SUFFIXES = (".css", ".js", ".woff2", ".svg", ".png", ".jpg", ".ico")


def mount_frontend(app: FastAPI, frontend_dir: str) -> None:
    root = Path(frontend_dir).resolve()
    if not (root / "index.html").is_file():
        raise RuntimeError(f"MIHWAR_FRONTEND_DIR does not contain index.html: {root}")

    @app.middleware("http")
    async def frontend_headers(request: Request, call_next):
        path = request.url.path
        if any(part.startswith(".") for part in path.split("/") if part):
            return PlainTextResponse("Not Found", status_code=404)
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        lower = path.lower()
        if lower.endswith(".html"):
            response.headers["Cache-Control"] = "no-store"
        elif lower.endswith(STATIC_SUFFIXES):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/", include_in_schema=False)
    def _root():
        return RedirectResponse("/index.html", status_code=302)

    # Mounted last so /api/* keeps priority.
    app.mount("/", StaticFiles(directory=str(root), html=False), name="frontend")
