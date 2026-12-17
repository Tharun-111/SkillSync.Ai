"""Opt-in, server-side OpenID Connect for the restricted web workspace."""
import hashlib
import hmac
import os
import re
import secrets
import time
from urllib.parse import urlsplit

import httpx
from authlib.integrations.base_client.errors import OAuthError
from authlib.integrations.starlette_client import OAuth
from joserfc.errors import JoseError
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import JSONResponse, RedirectResponse

from ..config import settings
from ..database import get_db
from ..models import SocialIdentity, SocialTicket, User
from ..security import create_token, hash_password

router = APIRouter(prefix="/auth/social")
oauth = OAuth()
providers = {}
COOKIE = "__Host-skillsync-social-ticket"
GOOGLE = "https://accounts.google.com"
MICROSOFT = "https://login.microsoftonline.com"
PERSONAL_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"


def configure(app):
    if (not settings.hosted or settings.demo
            or os.getenv("SKILLSYNC_RESTRICTED_INGRESS_VERIFIED") != "1"
            or os.getenv("SKILLSYNC_ENABLE_SOCIAL_AUTH") != "1"):
        return
    origin = os.getenv("PILOT_ORIGIN", "")
    url = urlsplit(origin)
    if (url.scheme != "https" or not url.hostname or url.username
            or origin != f"https://{url.netloc}" or len(settings.configured_secret) < 32):
        raise RuntimeError("Social sign-in requires the restricted HTTPS origin and a strong secret")
    tenant = os.getenv("SKILLSYNC_MICROSOFT_TENANT", "consumers").lower()
    if tenant != "consumers" and not re.fullmatch(UUID, tenant):
        raise RuntimeError("Select Microsoft personal accounts or supply a single approved tenant ID")
    options = (
        ("google", GOOGLE, GOOGLE + "/.well-known/openid-configuration"),
        ("microsoft", f"{MICROSOFT}/{PERSONAL_TENANT if tenant == 'consumers' else tenant}/v2.0",
         f"{MICROSOFT}/{tenant}/v2.0/.well-known/openid-configuration"),
    )
    for name, issuer, metadata in options:
        client_id = os.getenv(f"SKILLSYNC_{name.upper()}_CLIENT_ID", "").strip()
        client_secret = os.getenv(f"SKILLSYNC_{name.upper()}_CLIENT_SECRET", "").strip()
        if not client_id or not client_secret:
            continue
        oauth.register(name, client_id=client_id, client_secret=client_secret,
                       server_metadata_url=metadata,
                       client_kwargs={"scope": "openid profile", "code_challenge_method": "S256", "timeout": 12.0})
        providers[name] = (issuer, origin)
    if providers:
        secret = hmac.digest(settings.configured_secret.encode(), b"skillsync-oidc-state-v1", "sha256").hex()
        app.add_middleware(SessionMiddleware, secret_key=secret, session_cookie="__Host-skillsync-oidc",
                           max_age=300, https_only=True, same_site="lax")


def _digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _redirect(path):
    return RedirectResponse(path, 303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


def _failure():
    return _redirect("/#/social-error")


def resolve_user(db, provider, expected_issuer, claims):
    sub = claims.get("sub")
    if (claims.get("iss") != expected_issuer or not isinstance(sub, str)
            or not sub or len(sub) > 255):
        raise ValueError("Invalid provider subject or issuer")
    if provider == "microsoft" and claims.get("tid") != expected_issuer.split("/")[-2]:
        raise ValueError("Unexpected Microsoft tenant")
    stmt = select(SocialIdentity).where(SocialIdentity.provider == provider,
                                        SocialIdentity.issuer == expected_issuer,
                                        SocialIdentity.subject == sub)
    found = db.scalar(stmt)
    if found:
        return found.user_id
    # No provider email, access token or refresh token is kept. The placeholder
    # cannot merge or take over an existing email/password account.
    user = User(name="SkillSync member", email=f"social-{secrets.token_hex(20)}@example.invalid",
                password_hash=hash_password(secrets.token_urlsafe(48)))
    try:
        db.add(user)
        db.flush()
        db.add(SocialIdentity(provider=provider, issuer=expected_issuer, subject=sub, user_id=user.id))
        db.commit()
        return user.id
    except IntegrityError:
        db.rollback()
        found = db.scalar(stmt)
        if found is None:
            raise
        return found.user_id


@router.get("/providers")
def available():
    return [p for p in ("google", "microsoft") if p in providers]


@router.post("/{provider}/start")
async def start(provider: str, request: Request):
    if provider not in providers:
        raise HTTPException(404, "Provider not available")
    _, origin = providers[provider]
    if request.headers.get("origin") != origin:
        raise HTTPException(403, "Same-origin request required")
    request.session.clear()
    try:
        options = {"response_mode": "query"} if provider == "microsoft" else {}
        return await oauth.create_client(provider).authorize_redirect(
            request, f"{origin}/api/auth/social/{provider}/callback", **options,
        )
    except (OAuthError, httpx.HTTPError, ValueError):
        return _failure()


@router.get("/{provider}/callback")
async def callback(provider: str, request: Request, db: Session = Depends(get_db)):
    if provider not in providers:
        raise HTTPException(404, "Provider not available")
    issuer, _ = providers[provider]
    try:
        token = await oauth.create_client(provider).authorize_access_token(
            request, claims_options={"iss": {"essential": True, "values": [issuer]}}, leeway=30,
        )
        claims = token.get("userinfo")
        if not claims:
            return _failure()
        user_id = resolve_user(db, provider, issuer, claims)
    except (OAuthError, JoseError, httpx.HTTPError, ValueError, IntegrityError):
        return _failure()
    finally:
        request.session.clear()
    code = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute(delete(SocialTicket).where(SocialTicket.expires <= now))
    db.add(SocialTicket(digest=_digest(code), user_id=user_id, expires=now + 90))
    db.commit()
    response = _redirect("/#/social-complete")
    response.set_cookie(COOKIE, code, max_age=90, secure=True, httponly=True, samesite="lax")
    return response


@router.post("/finish")
def finish(request: Request, db: Session = Depends(get_db)):
    if not providers:
        raise HTTPException(404, "Provider not available")
    if request.headers.get("origin") != next(iter(providers.values()))[1]:
        raise HTTPException(403, "Same-origin request required")
    code = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", code):
        raise HTTPException(401, "No social sign-in is pending")
    user_id = db.scalar(delete(SocialTicket).where(
        SocialTicket.digest == _digest(code), SocialTicket.expires > int(time.time()),
    ).returning(SocialTicket.user_id))
    db.commit()
    if user_id is None:
        raise HTTPException(401, "No social sign-in is pending")
    response = JSONResponse({"token": create_token(user_id)})
    response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="lax")
    return response
