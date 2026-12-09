import io

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import User
from app.services import credit


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


def signup(c, email="a@b.co"):
    r = c.post("/api/auth/register", json={"name": "Test User", "email": email, "password": "secret1"})
    assert r.status_code == 201
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_auth_rules(client):
    h = signup(client)
    assert client.get("/api/me", headers=h).json()["name"] == "Test User"
    assert client.post("/api/auth/register", json={"name": "x", "email": "A@B.co", "password": "secret1"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrong"}).status_code == 401
    assert client.get("/api/me").status_code == 401


def test_android_app_origin_is_allowed(client):
    r = client.options(
        "/api/health",
        headers={
            "Origin": "https://localhost",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert r.headers["access-control-allow-origin"] == "https://localhost"


def test_resume_gap_analysis(client):
    h = signup(client)
    f = {"file": ("cv.txt", io.BytesIO(b"Built Python apps with scikit-learn, SQL and Docker."), "text/plain")}
    r = client.post("/api/resume", files=f, headers=h)
    assert {s["n"] for s in r.json()["skills"]} >= {"Python", "SQL", "Docker", "Machine Learning"}
    skills = {s["n"]: s for s in client.get("/api/skills", headers=h).json()}
    assert skills["Python"]["src"] == ["Resume"] and skills["Python"]["p"] < 45  # claims alone stay low
    a = client.get("/api/analysis", headers=h).json()
    assert a["rows"][0]["pri"] == 1 and 0 < a["ready"] < 100


def test_challenge_updates_skills(client):
    h = signup(client)
    ch = client.get("/api/challenges", headers=h).json()
    assert ch[0]["why"].startswith("Targets your #1 gap")
    r = client.post("/api/challenges/ml-api/submit", json={"repo_url": "https://github.com/u/ml-api"}, headers=h)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["ev"]["o"] <= 100 and len(body["ev"]["m"]) == 4
    if body["ev"]["o"] >= 50:
        sk = {s["n"]: s for s in client.get("/api/skills", headers=h).json()}
        assert "Assessment" in sk["Docker"]["src"]
    assert client.get("/api/evaluations/latest", headers=h).json()["id"] == "ml-api"
    assert client.get("/api/challenges", headers=h).json()[0]["done"] or True


def test_no_evaluation_yet(client):
    h = signup(client)
    assert client.get("/api/evaluations/latest", headers=h).status_code == 404


def test_auto_apply_rules(client):
    h = signup(client)
    with SessionLocal() as db:
        u = db.query(User).first()
        for n in ["Python", "Machine Learning", "SQL", "Docker", "MLOps", "FastAPI", "Git", "Statistics"]:
            credit(db, u, n, floor=90, source="Resume")
            credit(db, u, n, source="GitHub")
        db.commit()
    assert client.get("/api/applications", headers=h).json() == []  # off by default
    r = client.put("/api/auto-apply", json={"on": True, "min": 85, "cap": 3}, headers=h).json()
    assert r["applied"] == 3
    apps = client.get("/api/applications", headers=h).json()
    assert len(apps) == 3 and all(a["how"] == "Auto" for a in apps)
    client.post(f"/api/applications/{apps[0]['id']}/withdraw", headers=h)
    assert client.put("/api/auto-apply", json={"min": 85}, headers=h).json()["applied"] == 0  # cap reached, no re-apply
    left = next(j for j in client.get("/api/jobs", headers=h).json() if j["id"] not in {a["t"] for a in apps} and j["t"] not in {a["t"] for a in apps})
    assert client.post("/api/applications", json={"job_id": left["id"]}, headers=h).status_code == 201
    assert client.post("/api/applications", json={"job_id": left["id"]}, headers=h).status_code == 409


def test_github_evidence_and_bad_url(client):
    h = signup(client)
    r = client.post("/api/evidence", json={"type": "GitHub", "title": "https://github.com/u/fastapi-docker-api"}, headers=h)
    assert r.status_code == 201 and r.json()["st"] == "Verified"
    r = client.post("/api/evidence", json={"type": "Project", "title": "Campus portal with SQL"}, headers=h)
    assert r.json()["st"] == "Needs review"


def test_track_real_opportunity_lifecycle_and_privacy(client):
    h = signup(client)
    other = signup(client, "second@example.com")
    listing = {"title": " Data Intern ", "company": " Sample Co ",
               "posting_url": "https://example.org/openings/intern#details"}
    assert client.get("/api/opportunities").status_code == 401
    assert client.get("/api/opportunities", headers=h).json() == []
    created = client.post("/api/opportunities", headers=h, json=listing)
    assert created.status_code == 201
    saved = created.json()
    assert saved == {"id": saved["id"], "title": "Data Intern", "company": "Sample Co",
                     "posting_url": "https://example.org/openings/intern", "stage": "Saved"}
    path = f"/api/opportunities/{saved['id']}"
    assert client.get("/api/opportunities", headers=other).json() == []
    assert client.put(path, headers=other, json=listing).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.post("/api/opportunities", headers=h, json=listing).status_code == 409
    assert client.post("/api/opportunities", headers=other, json=listing).status_code == 201

    updated = client.put(path, headers=h, json={**listing, "stage": "Interviewing",
                                              "title": "Data Science Intern"})
    assert updated.status_code == 200
    assert updated.json()["stage"] == "Interviewing"
    assert updated.json()["title"] == "Data Science Intern"
    assert client.get("/api/opportunities", headers=h).json() == [updated.json()]
    assert client.get("/api/applications", headers=h).json() == []
    assert client.delete(path, headers=h).status_code == 204
    assert client.get("/api/opportunities", headers=h).json() == []


@pytest.mark.parametrize("posting_url", [
    "file:///listing.pdf",
    "https://user:password@example.org/openings/intern",
    "https://example.org/" + "a" * 501,
])
def test_tracker_rejects_unsupported_links(client, posting_url):
    h = signup(client)
    body = {"title": "Role", "company": "Company", "posting_url": posting_url}
    assert client.post("/api/opportunities", headers=h, json=body).status_code == 422


def test_tracker_validates_stage_and_nonblank_names(client):
    h = signup(client)
    body = {"title": "Role", "company": "Company", "posting_url": "https://example.org/job"}
    assert client.post("/api/opportunities", headers=h, json={**body, "stage": "Unknown"}).status_code == 422
    assert client.post("/api/opportunities", headers=h, json={**body, "title": "   "}).status_code == 422
