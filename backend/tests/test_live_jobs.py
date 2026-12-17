import asyncio

import httpx
from fastapi.testclient import TestClient

from app import live_jobs
from app.database import Base, engine
from app.main import app

G = live_jobs.BOARDS["stripe"]
L = live_jobs.BOARDS["sprinto"]


def _gh():
    h = "https://job-boards.greenhouse.io"
    return {"jobs": [
        {"id": 1, "internal_job_id": 11, "title": "Data Analyst Intern", "location": {"name": "Bengaluru"},
         "absolute_url": f"{h}/stripe/jobs/1#details"},
        {"id": 2, "internal_job_id": 12, "title": "Senior Security Engineer", "location": {"name": "Chennai"},
         "absolute_url": "https://stripe.com/jobs/2"},
        {"id": 3, "internal_job_id": None, "title": "Join the talent pool", "absolute_url": f"{h}/stripe/jobs/3"},
        {"id": 4, "internal_job_id": 14, "title": "Not employer-owned", "absolute_url": "https://not-stripe.invalid/jobs/4"},
        {"id": 5, "internal_job_id": 15, "title": "Wrong board", "absolute_url": f"{h}/other/jobs/5"},
        {"id": 6, "internal_job_id": 16, "title": "Credential-style link",
         "absolute_url": "https://stripe.com@not-stripe.invalid/job/6"},
    ]}


def _lever():
    return [{"id": "abc", "text": "Full Stack Developer Intern",
             "categories": {"location": "Remote (India)", "allLocations": ["Remote (India)", "Bengaluru"]},
             "workplaceType": "remote", "hostedUrl": "https://jobs.lever.co/Sprinto/abc"}]


def test_employer_urls_and_match_filters():
    rows = live_jobs._normalize(G, _gh()) + live_jobs._normalize(L, _lever())
    assert {item["id"] for item in rows} == {"greenhouse:stripe:1", "greenhouse:stripe:2", "lever:Sprinto:abc"}
    one, count = live_jobs.find_postings(rows, role="Data Analyst", location="India", internships_only=True)
    assert count == 1 and one[0]["title"] == "Data Analyst Intern" and one[0]["target_title_match"]
    assert one[0]["posting_url"] == "https://job-boards.greenhouse.io/stripe/jobs/1"
    second, count = live_jobs.find_postings(rows, role="Full-Stack Developer", location="Remote")
    assert count == 1 and second[0]["source"] == "Lever"
    search, count = live_jobs.find_postings(rows, role="Data Analyst", query="security stripe", location="Chennai")
    assert count == 1 and not search[0]["target_title_match"]
    assert live_jobs.find_postings(rows, role="Data Analyst", location="Hyderabad") == ([], 0)
    assert not live_jobs.region_matches("India", "indianapolis, usa")


def test_outbound_urls_are_fixed_and_oversized_or_failed_payloads_are_discarded(monkeypatch):
    monkeypatch.setenv("SKILLSYNC_LIVE_JOB_BOARDS", "sprinto,https://not-valid.invalid,stripe,sprinto")
    assert live_jobs.active_boards() == (L, G)
    seen = []

    def mock(request):
        seen.append((request.method, str(request.url)))
        if request.url.host == "boards-api.greenhouse.io":
            return httpx.Response(200, json=_gh())
        return httpx.Response(302, headers={"Location": "https://untrusted.invalid/secret"})

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock), follow_redirects=False) as c:
            assert len((await live_jobs._fetch(c, G))[1]) == 2
            assert (await live_jobs._fetch(c, L))[1] is None
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"x" * 400))) as c:
            monkeypatch.setattr(live_jobs, "MAX_BYTES", 399)
            assert (await live_jobs._fetch(c, G))[1] is None

    asyncio.run(check())
    assert seen == [("GET", "https://boards-api.greenhouse.io/v1/boards/stripe/jobs"),
                    ("GET", "https://api.lever.co/v0/postings/Sprinto?mode=json")]


def test_snapshot_cache_dedupes_and_drops_old_results_on_outage(monkeypatch):
    monkeypatch.setattr(live_jobs, "_snapshot", None)
    monkeypatch.setattr(live_jobs, "_refresh", None)
    monkeypatch.setattr(live_jobs, "active_boards", lambda: (G, L))
    calls, status = [], [True]
    result = live_jobs._normalize(G, _gh())[0]

    async def fake(_client, board):
        calls.append(board)
        await asyncio.sleep(0)
        return board, ([result, result] if status[0] else None)

    monkeypatch.setattr(live_jobs, "_fetch", fake)

    async def check():
        a, b = await asyncio.gather(live_jobs.snapshot(), live_jobs.snapshot())
        assert a == b and len(calls) == 2 and len(a[1]) == 1
        assert (await live_jobs.snapshot()) == a and len(calls) == 2
        monkeypatch.setattr(live_jobs, "CHECK_SECONDS", 0)
        status[0] = False
        _, rows, sources = await live_jobs.snapshot()
        assert rows == [] and all(source["status"] == "unavailable" for source in sources)

    asyncio.run(check())


def test_live_job_endpoint_authentication_filter_and_partial_status(monkeypatch):
    monkeypatch.setattr(live_jobs, "snapshot", fake_snapshot)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        assert c.get("/api/jobs/recommendations").status_code == 401
        token = c.post("/api/auth/register", json={"name": "Fictional Tester", "email": "feed@example.com",
                                                  "password": "synthetic-pass"}).json()["token"]
        h = {"Authorization": "Bearer " + token}
        c.put("/api/target", headers=h, json={"role": "Data Analyst"})
        r = c.get("/api/jobs/recommendations?location=India&internships_only=true", headers=h)
        assert r.status_code == 200
        assert r.headers["Cache-Control"] == "no-store"
        payload = r.json()
        assert payload["total"] == 1 and payload["jobs"][0]["company"] == "Stripe"
        assert payload["sources"][1]["status"] == "unavailable"
        assert payload["checked_at"] and payload["refresh_seconds"] == 120
        assert c.get("/api/applications", headers=h).json() == []
        assert c.get("/api/jobs/recommendations?q=" + "a" * 101, headers=h).status_code == 422


async def fake_snapshot():
    return ("2026-12-17T19:00:00+00:00", live_jobs._normalize(G, _gh()),
            [{"company": "Stripe", "source": "Greenhouse", "status": "checked"},
             {"company": "Sprinto", "source": "Lever", "status": "unavailable"}])
