import pytest
from fastapi.testclient import TestClient

from app import coach
from app.config import settings
from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_offline_coach_and_disabled_cloud(client, monkeypatch):
    from uuid import uuid4
    user = f"{uuid4().hex}@example.org"
    response = client.post("/api/auth/register", json={"name":"Coach Test","email":user,"password":"example-long-secret"})
    h = {"Authorization": "Bearer " + response.json()["token"]}
    monkeypatch.delenv("COACH_ALLOWED_EMAILS", raising=False)
    assert client.get("/api/coach/models").status_code == 401
    models = client.get("/api/coach/models", headers=h)
    assert models.headers["cache-control"] == "no-store"
    assert [v["id"] for v in models.json() if v["available"]] == ["local"]
    outcomes = [client.post("/api/coach/plan", headers=h, json={"task": t}) for t in coach.TASKS]
    assert all(r.status_code == 200 and r.json()["model"] == "local" for r in outcomes)
    assert len({r.json()["plan"] for r in outcomes}) == 4
    assert client.post("/api/coach/plan", headers=h, json={"model":"openai"}).status_code == 422
    assert client.post("/api/coach/plan", headers=h, json={"model":"openai", "consent":True}).status_code == 409


@pytest.mark.parametrize("provider,fragment,result",[
    ("openai","api.openai.com",{"choices":[{"message":{"content":"Mock text"}}]}),
    ("openrouter","openrouter.ai",{"choices":[{"message":{"content":"Mock text"}}]}),
    ("gemini","generativelanguage.googleapis.com",{"candidates":[{"content":{"parts":[{"text":"Mock text"}]}}]}),
    ("anthropic","api.anthropic.com",{"content":[{"type":"text","text":"Mock text"}]}),
])
def test_provider_request_shapes_and_private_data(client, monkeypatch, provider, fragment, result):
    import httpx
    from uuid import uuid4
    mail = f"{uuid4().hex}@example.org"
    r = client.post("/api/auth/register", json={"name":"Private Name","email":mail,"password":"example-long-secret"})
    headers = {"Authorization": "Bearer " + r.json()["token"]}
    _, key, model = coach.PROVIDERS[provider]
    monkeypatch.setenv("COACH_ALLOWED_EMAILS", mail)
    monkeypatch.setenv(key, "example-key")
    monkeypatch.setenv(model, "mock-model")
    real_client = httpx.Client
    def capture(req):
        assert fragment in str(req.url)
        text = req.content.decode()
        assert "Machine Learning Engineer" in text and "SQL" in text
        for private in [mail, "Private Name", "example-long-secret"]:
            assert private not in text
        return httpx.Response(200, json=result)
    monkeypatch.setattr(coach.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(capture),**kwargs))
    r = client.post("/api/coach/plan",json={"model":provider,"consent":True},headers=headers)
    assert r.status_code == 200
    assert r.json() == {"model":provider,"plan":"Mock text"}


def test_demo_separates_users_and_refuses_private_intake(client, monkeypatch):
    monkeypatch.setattr(settings,"demo",True)
    assert client.get("/api/health").json()["mode"] == "demo"
    a = client.post("/api/auth/demo")
    b = client.post("/api/auth/demo")
    h = {"Authorization":"Bearer " + a.json()["token"]}
    h2 = {"Authorization":"Bearer " + b.json()["token"]}
    assert a.status_code == b.status_code == 201
    assert a.json()["token"] != b.json()["token"]
    assert client.post("/api/auth/register",json={}).status_code == 403
    assert client.post("/api/resume",headers=h).status_code == 403
    assert client.post("/api/evidence",headers=h,json={}).status_code == 403
    assert client.put("/api/me",headers=h,json={"name":"Real Name"}).status_code == 403
    assert client.post("/api/challenges/ml-api/submit",headers=h,json={}).status_code == 403
    rows = client.get("/api/opportunities",headers=h).json()
    assert rows[0]["title"].endswith("(sample)")
    assert client.delete(f"/api/opportunities/{rows[0]['id']}",headers=h2).status_code == 404
    assert client.post("/api/coach/plan",headers=h,json={}).status_code == 200
