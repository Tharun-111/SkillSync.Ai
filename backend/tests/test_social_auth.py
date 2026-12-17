import time
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import SocialIdentity, SocialTicket, User
from app.routers import social
from app.security import hash_password

BASE = "https://pilot.example"
ISSUER = social.GOOGLE
ORIGIN = {"Origin": BASE}


def test_existing_email_login_works_without_social_buttons():
    with TestClient(app) as c:
        assert c.get("/api/auth/social/providers").json() == []
        assert c.post("/api/auth/social/google/start").status_code == 404
        assert c.get("/api/auth/social/google/callback").status_code == 404
        assert c.post("/api/auth/social/finish").status_code == 404


def test_repeat_provider_identity_never_merges_with_claimed_email():
    Base.metadata.create_all(engine)
    marker = f"registered-{time.time_ns()}@example.invalid"
    with SessionLocal() as db:
        local = User(name="Local account", email=marker, password_hash=hash_password("fake-unit-password"))
        db.add(local)
        db.commit()
        first_user = social.resolve_user(db, "google", ISSUER, {"iss": ISSUER, "sub": marker, "email": marker})
        repeat_user = social.resolve_user(db, "google", ISSUER, {"iss": ISSUER, "sub": marker, "email": "different@example.invalid"})
        assert first_user == repeat_user != local.id
        assert db.get(User, first_user).email != marker
        assert db.get(User, first_user).name == "SkillSync member"
        with pytest.raises(ValueError):
            social.resolve_user(db, "google", ISSUER, {"iss": "https://wrong.example", "sub": marker})
        with pytest.raises(ValueError):
            social.resolve_user(db, "microsoft", f"{social.MICROSOFT}/{social.PERSONAL_TENANT}/v2.0",
                                {"iss": f"{social.MICROSOFT}/{social.PERSONAL_TENANT}/v2.0", "tid": "wrong", "sub": marker})


def test_oauth_authorization_request_and_one_time_ticket(monkeypatch):
    for key in ("ALL_PROXY", "all_proxy", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        monkeypatch.delenv(key, raising=False)
    for k, v in {
        "SKILLSYNC_ENABLE_SOCIAL_AUTH": "1", "SKILLSYNC_RESTRICTED_INGRESS_VERIFIED": "1",
        "SKILLSYNC_GOOGLE_CLIENT_ID": "fake-client", "SKILLSYNC_GOOGLE_CLIENT_SECRET": "fake-secret",
        "PILOT_ORIGIN": BASE,
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(social.settings, "hosted", True)
    monkeypatch.setattr(social, "oauth", social.OAuth())
    monkeypatch.setattr(social, "providers", {})
    wired = FastAPI()
    social.configure(wired)
    wired.include_router(social.router, prefix="/api")
    client = social.oauth.create_client("google")
    async def metadata():
        return {"authorization_endpoint": ISSUER + "/authorize"}
    monkeypatch.setattr(client, "load_server_metadata", metadata)
    begin = "/api/auth/social/google/start"
    callback = "/api/auth/social/google/callback"
    finish = "/api/auth/social/finish"
    Base.metadata.create_all(engine)
    with TestClient(wired, base_url=BASE, follow_redirects=False) as c:
        assert c.get("/api/auth/social/providers").json() == ["google"]
        assert c.post(begin).status_code == 403
        start = c.post(begin, headers=ORIGIN)
        assert start.status_code in (302, 303)
        params = parse_qs(urlsplit(start.headers["location"]).query)
        assert params["redirect_uri"] == [BASE + callback]
        assert params["response_type"] == ["code"]
        assert params["scope"] == ["openid profile"]
        assert params["code_challenge_method"] == ["S256"]
        assert params["state"] and params["nonce"]
        assert c.get(callback, params={"code": "dummy", "state": "wrong"}).headers["location"] == "/#/social-error"
        c.post(begin, headers=ORIGIN)
        async def identity(request, **kwargs):
            assert kwargs["claims_options"]["iss"]["values"] == [ISSUER]
            return {"userinfo": {"iss": ISSUER, "sub": f"fixture-{time.time_ns()}"}}
        monkeypatch.setattr(client, "authorize_access_token", identity)
        answer = c.get(callback)
        assert answer.headers["location"] == "/#/social-complete"
        assert "HttpOnly" in answer.headers["set-cookie"]
        ticket = c.cookies.get(social.COOKIE)
        assert ticket not in answer.headers["location"]
        assert c.post(finish).status_code == 403
        consumed = c.post(finish, headers=ORIGIN)
        assert consumed.status_code == 200 and consumed.json()["token"]
        c.cookies.set(social.COOKIE, ticket)
        assert c.post(finish, headers=ORIGIN).status_code == 401
        with SessionLocal() as db:
            assert db.get(SocialTicket, social._digest(ticket)) is None
            assert db.scalar(select(SocialIdentity).where(SocialIdentity.subject.like("fixture-%")))
