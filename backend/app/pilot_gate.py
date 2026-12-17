"""Outer gate for the synthetic Render pilot. No app runs during gate verification."""
import hashlib
import hmac
import os
import re
import secrets
import time
from html import escape
from urllib.parse import parse_qs, urlsplit

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

COOKIE = "__Host-skillsync-pilot"
LOGIN = "/_pilot/sign-in"
LOGOUT = "/_pilot/sign-out"
PILOT_LINK = "/skillsync-ai-tn01"
TTL = 4 * 60 * 60


def make_gate(origin, password_sha256, signing_key, upstream=None, social_redirects=False):
    address = urlsplit(origin)
    if (
        address.scheme != "https"
        or not address.hostname
        or origin != f"https://{address.netloc}"
        or address.username is not None
        or not re.fullmatch(r"[0-9a-f]{64}", password_sha256)
        or len(signing_key) < 32
    ):
        raise RuntimeError("Set a valid pilot HTTPS origin, password digest and strong signing key")
    key = hmac.digest(signing_key.encode(), b"skillsync-private-pilot-v1", "sha256")

    def decorate(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    def sign(payload):
        return hmac.digest(key, payload.encode("ascii"), "sha256").hex()

    def valid(token):
        if not re.fullmatch(r"[0-9]{1,12}\.[a-f0-9]{32}\.[a-f0-9]{64}", token):
            return False
        expiry, nonce, supplied = token.split(".")
        return time.time() < int(expiry) <= time.time() + TTL and hmac.compare_digest(
            supplied, sign(f"{expiry}.{nonce}")
        )

    def form(message="", status=200):
        response = HTMLResponse(
            "<!doctype html><html lang=en><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>SkillSync AI_tn01</title><main><h1>SkillSync AI_tn01</h1>"
            "<p>Use only fictional data in this test.</p>"
            f"<p>{escape(message)}</p><form method=post action='{LOGIN}'>"
            "<label>Test access code <input name=code type=password "
            "autocomplete=current-password required maxlength=128></label> "
            "<button>Continue</button></form></main></html>",
            status_code=status,
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        )
        return response

    async def gate(scope, receive, send):
        if scope["type"] == "lifespan":
            if upstream is not None:
                return await upstream(scope, receive, send)
            while True:
                event = await receive()
                if event["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif event["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        request = Request(scope, receive)
        path, method = scope["path"], request.method
        same_origin = request.headers.get("origin") == origin
        logged_in = valid(request.cookies.get(COOKIE, ""))
        if request.headers.get("host") != address.netloc:
            response = Response(status_code=400)
        elif path == PILOT_LINK and method in {"GET", "HEAD"}:
            response = RedirectResponse("/", 303)
        elif path == LOGIN and method == "GET":
            response = form()
        elif path == LOGIN and method == "POST" and same_origin:
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 1024:
                    return await decorate(Response(status_code=413))(scope, receive, send)
                body.extend(chunk)
            try:
                if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
                    raise ValueError
                code, = parse_qs(body.decode("ascii"), max_num_fields=2, strict_parsing=True)["code"]
                allowed = hmac.compare_digest(hashlib.sha256(code.encode()).hexdigest(), password_sha256)
            except (KeyError, ValueError):
                allowed = False
            if allowed:
                payload = f"{int(time.time()) + TTL}.{secrets.token_hex(16)}"
                response = RedirectResponse("/", 303)
                response.set_cookie(COOKIE, f"{payload}.{sign(payload)}", max_age=TTL,
                                    secure=True, httponly=True, samesite="lax" if social_redirects else "strict")
            else:
                response = form("That access code didn't match.", 401)
        elif path == LOGOUT and method == "POST" and same_origin:
            response = RedirectResponse(LOGIN, 303)
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="lax" if social_redirects else "strict")
        elif method not in {"GET", "HEAD", "OPTIONS"} and not same_origin:
            response = JSONResponse({"detail": "Same-origin request required"}, 403)
        elif not logged_in:
            if path == "/" and method in {"GET", "HEAD"}:
                response = RedirectResponse(LOGIN, 303)
            else:
                response = JSONResponse({"detail": "Pilot access required"}, 401)
        elif upstream is None:
            response = JSONResponse({"status": "gate-only", "workspace_enabled": False})
        else:
            async def no_cache(message):
                if message["type"] == "http.response.start":
                    headers = message.get("headers", [])
                    message["headers"] = [
                        (name, value) for name, value in headers
                        if name.lower() not in {b"cache-control", b"referrer-policy"}
                    ] + [(b"cache-control", b"no-store"), (b"referrer-policy",
                           b"no-referrer" if path.endswith("/callback") else b"same-origin")]
                await send(message)
            return await upstream(scope, receive, no_cache)
        return await decorate(response)(scope, receive, send)

    return gate


def create_app():
    origin = os.environ.get("PILOT_ORIGIN", "")
    digest = os.environ.get("PILOT_PASSWORD_SHA256", "")
    key = os.environ.get("SECRET_KEY", "")
    if os.getenv("SKILLSYNC_RESTRICTED_INGRESS_VERIFIED") != "1":
        return make_gate(origin, digest, key)
    # Set the workspace flags before importing any application settings.
    os.environ.update(SKILLSYNC_HOSTED="1", SKILLSYNC_DEMO="0", EVAL_MODE="simulated")
    dsn = os.getenv("DATABASE_URL", "")
    for prefix in ("postgresql://", "postgres://"):
        if dsn.startswith(prefix):
            dsn = "postgresql+psycopg://" + dsn[len(prefix):]
            break
    if not dsn.startswith("postgresql+psycopg://"):
        raise RuntimeError("Pilot requires dedicated PostgreSQL")
    query = parse_qs(urlsplit(dsn).query)
    if query.get("sslmode") != ["verify-full"]:
        raise RuntimeError("Pilot database must verify the PostgreSQL TLS certificate and host")
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        os.environ.pop(name, None)
    os.environ["DATABASE_URL"] = dsn
    from .main import app
    from .routers.social import providers
    return make_gate(origin, digest, key, app, social_redirects=bool(providers))
