from fastapi.testclient import TestClient
from app import public_showcase


def test_read_only_showcase_and_asset_allowlist():
    with TestClient(public_showcase.app) as c:
        r = c.get("/")
        assert r.status_code == 200 and "SkillSync AI_tn01" in r.text
        assert r.headers["content-security-policy"].startswith("default-src 'self'")
        assert c.head("/skillsync-ai-tn01").status_code == 200
        assert c.get("/assets/gap-learning.js").status_code == 200
        assert c.get("/assets/pilot_gate.py").status_code == 404
        assert c.get("/assets/../.env").status_code == 404
        assert c.get("/docs").status_code == 404
        assert c.get("/api/health").json() == {
            "status": "ok", "mode": "public-showcase", "accounts": False, "uploads": False
        }
        for path in ("/api/auth/register", "/api/auth/login", "/api/resume", "/api/opportunities", "/_pilot/sign-in"):
            assert c.post(path, json={"fake": "test"}).status_code in (404, 405)
        assert c.post("/api/jobs/recommendations").status_code == 405


def test_public_feed_filters_allowlisted_results_without_an_account(monkeypatch):
    row = {"id": "fixture", "title": "Sample Software Intern", "company": "Fixture",
           "location": "Chennai", "workplace": "", "posting_url": "https://example.org/jobs/fixture",
           "source": "Greenhouse", "internship": True}
    async def fixture_snapshot():
        return "2026-12-17T00:00:00+00:00", [row], [{"company": "Fixture", "status": "checked"}]
    monkeypatch.setattr(public_showcase.live_jobs, "snapshot", fixture_snapshot)
    with TestClient(public_showcase.app) as c:
        r = c.get("/api/jobs/recommendations?q=software&location=India&internships_only=true")
        assert r.status_code == 200 and r.json()["jobs"][0]["id"] == "fixture"
        assert c.get("/api/jobs/recommendations?location=Paris").json()["total"] == 0
        assert c.get("/api/jobs/recommendations", params={"q": "x" * 101}).status_code == 422
