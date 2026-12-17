import hashlib

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.pilot_gate import COOKIE, LOGIN, LOGOUT, make_gate

ORIGIN = "https://skillsync-pilot.example"
CODE = "test-only-fixture-not-a-live-credential"
HASH = hashlib.sha256(CODE.encode()).hexdigest()
KEY = "not-an-actual-secret-only-for-unit-tests"


def test_rejects_missing_security_settings():
    for config in [("http://bad.example", HASH, KEY), (ORIGIN, "", KEY), (ORIGIN, HASH, "")]:
        with pytest.raises(RuntimeError, match="strong signing key"):
            make_gate(*config)


def test_gate_only_requires_correct_passphrase_and_origin():
    with TestClient(make_gate(ORIGIN, HASH, KEY), base_url=ORIGIN, follow_redirects=False) as c:
        assert c.get("/skillsync-ai-tn01").headers["location"] == "/"
        assert c.get("/").headers["location"] == LOGIN
        assert c.get(LOGIN).headers["referrer-policy"] == "same-origin"
        for path in ("/api/health", "/api/resume", "/docs", "/css/styles.css"):
            assert c.get(path).status_code == 401
        assert c.post(LOGIN, data={"code": CODE}).status_code == 403
        assert c.post(LOGIN, data={"code": "wrong"}, headers={"Origin": ORIGIN}).status_code == 401
        assert c.post(LOGIN, content=b"code=" + b"x" * 1100, headers={"Origin": ORIGIN}).status_code == 413
        accepted = c.post(LOGIN, data={"code": CODE}, headers={"Origin": ORIGIN})
        assert accepted.status_code == 303
        for attr in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"):
            assert attr in accepted.headers["set-cookie"]
        assert c.get("/api/health").json()["workspace_enabled"] is False
        assert c.post(LOGOUT, headers={"Origin": ORIGIN}).status_code == 303
        assert c.get("/api/health").status_code == 401


def test_preserves_api_authorization_and_rejects_wrong_origin_or_tampered_cookie():
    async def check_bearer(request):
        return JSONResponse({"bearer": request.headers.get("authorization")})

    app = Starlette(routes=[Route("/api/mine", check_bearer, methods=["GET", "POST"])])
    with TestClient(make_gate(ORIGIN, HASH, KEY, app), base_url=ORIGIN, follow_redirects=False) as c:
        assert c.get("/api/mine", headers={"Authorization": "Bearer test-token"}).status_code == 401
        assert c.get("/api/mine", headers={"Host": "bypass.example"}).status_code == 400
        c.post(LOGIN, data={"code": CODE}, headers={"Origin": ORIGIN})
        assert c.post("/api/mine", headers={"Origin": "https://unapproved.example"}).status_code == 403
        r = c.post("/api/mine", headers={"Origin": ORIGIN, "Authorization": "Bearer test-token"})
        assert r.json() == {"bearer": "Bearer test-token"}
        assert r.headers["cache-control"] == "no-store"
        assert r.headers["referrer-policy"] == "same-origin"
        token = c.cookies.get(COOKIE)
        c.cookies.clear()
        tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
        assert c.get("/api/mine", headers={"Cookie": f"{COOKIE}={tampered}"}).status_code == 401
