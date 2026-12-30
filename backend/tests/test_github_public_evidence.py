"""Offline regression coverage for the real GitHub evidence and grading routes."""
import httpx
import pytest

from app import github
from app.config import settings
from test_api import client, signup  # reuse isolated DB/TestClient fixtures


BASE = "/repos/example/portfolio"
SHA = "a" * 40
TREE_SHA = "b" * 40
FAKE_TOKEN = "fictional-test-token"
INFO = {"private": False, "visibility": "public", "default_branch": "release/latest",
        "description": "Python and SQL", "topics": ["fastapi"]}
TREE = {
    "truncated": False,
    "tree": [
        {"type": "blob", "mode": "100644", "path": "README.md"},
        {"type": "blob", "mode": "100644", "path": "src/main.py"},
        {"type": "blob", "mode": "100755", "path": "tools/test.sh"},
        {"type": "blob", "mode": "100644", "path": "extra #?.txt"},
        {"type": "blob", "mode": "120000", "path": "linked.md"},
        {"type": "blob", "mode": "100644", "path": "../outside"},
        {"type": "tree", "mode": "040000", "path": "src"},
    ],
}


class CountingStream(httpx.SyncByteStream):
    def __init__(self):
        self.chunks = 0

    def __iter__(self):
        for _ in range(100):
            self.chunks += 1
            yield b"x" * 4096

    def close(self):
        pass


def install_mock(monkeypatch, *, info=INFO, tree=TREE, raw_content=None,
                 metadata_status=200, redirect=False, commit=SHA, stream=None):
    """Use the actual client factory and assert which origin sees the token."""
    seen = []
    monkeypatch.setattr(settings, "github_token", FAKE_TOKEN)
    monkeypatch.setattr(settings, "eval_mode", "github")

    def handler(req):
        seen.append(req)
        host, path = req.url.host, req.url.path
        if host == "api.github.com":
            assert req.headers.get("Authorization") == f"Bearer {FAKE_TOKEN}"
            if path == BASE:
                if redirect:
                    return httpx.Response(301, headers={"Location": "https://different.invalid/target"})
                return httpx.Response(metadata_status, json=info)
            if path == BASE + "/commits/release/latest":
                assert b"release%2Flatest" in req.url.raw_path
                return httpx.Response(200, json={"sha": commit, "commit": {"tree": {"sha": TREE_SHA}}})
            if path == BASE + "/git/trees/" + TREE_SHA:
                assert req.url.params["recursive"] == "1"
                return httpx.Response(200, json=tree)
            if path == BASE + "/languages":
                return httpx.Response(200, json={"Python": 100})
        if host == "raw.githubusercontent.com":
            assert "Authorization" not in req.headers
            assert req.headers.get("Accept-Encoding") == "identity"
            assert path.startswith(f"/example/portfolio/{SHA}/")
            if path.endswith("extra #?.txt"):
                assert b"extra%20%23%3F.txt" in req.url.raw_path
                return httpx.Response(200, content=b"escaped")
            if path.endswith("src/main.py") and stream:
                return httpx.Response(200, stream=stream)
            if path.endswith("README.md"):
                if raw_content is not None:
                    return raw_content()
                return httpx.Response(200, content=b"Python FastAPI SQL and Docker tests.")
            return httpx.Response(200, content=b"from fastapi import FastAPI")
        raise AssertionError(f"Unexpected test request host/path: {host}{path}")

    real_client = httpx.Client

    def factory(*args, **kwargs):
        assert kwargs["follow_redirects"] is False
        return real_client(*args, **kwargs, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(github.httpx, "Client", factory)
    return seen


@pytest.mark.parametrize("info", [
    {"private": True, "visibility": "private", "default_branch": "main"},
    {"private": False, "visibility": "internal", "default_branch": "main"},
    {"default_branch": "main"},
    {"private": "false", "default_branch": "main"},
])
def test_nonpublic_metadata_denied_before_tree_reads(monkeypatch, info):
    seen = install_mock(monkeypatch, info=info)
    with pytest.raises(github.GitHubError, match="private"):
        github.fetch_repo("https://github.com/example/portfolio")
    assert [req.url.path for req in seen] == [BASE]


@pytest.mark.parametrize("url", [
    "https://github.com/../portfolio", "https://github.com/example/..",
    "https://github.com/example/.", "https://github.com/example/portfolio?x=1",
    "https://github.com/example/portfolio#fragment", "https://github.com.evil.invalid/example/portfolio",
    "https://github.com/exämple/portfolio",
])
def test_non_repository_paths_rejected_without_request(monkeypatch, url):
    seen = install_mock(monkeypatch)
    with pytest.raises(github.GitHubError):
        github.fetch_repo(url)
    assert seen == []


def test_ref_pinned_regular_files_and_token_boundary(monkeypatch):
    seen = install_mock(monkeypatch)
    repo = github.fetch_repo("https://github.com/example/portfolio.git")
    assert repo.branch == "release/latest"
    assert repo.commit == SHA
    assert repo.paths == ["README.md", "src/main.py", "tools/test.sh", "extra #?.txt"]
    assert repo.read("README.md", limit=6) == "Python"
    assert repo.read("README.md") == "Python FastAPI SQL and Docker tests."
    assert repo.read("extra #?.txt") == "escaped"
    assert repo.read("../outside") == ""
    assert repo.read("linked.md") == ""
    assert len([r for r in seen if r.url.host == "raw.githubusercontent.com"]) == 2


def test_bounded_stream_read_and_cache(monkeypatch):
    stream = CountingStream()
    seen = install_mock(monkeypatch, stream=stream)
    repo = github.fetch_repo("https://github.com/example/portfolio")
    assert len(repo.read("src/main.py", 100_000)) == github.MAX_READ_BYTES
    assert stream.chunks == 5
    assert len(repo.read("src/main.py", 6)) == 6
    assert len([r for r in seen if r.url.host == "raw.githubusercontent.com"]) == 1


def test_metadata_redirect_does_not_follow(monkeypatch):
    seen = install_mock(monkeypatch, redirect=True)
    with pytest.raises(github.GitHubError, match="Could not reach GitHub"):
        github.fetch_repo("https://github.com/example/portfolio")
    assert len(seen) == 1


def test_raw_redirect_does_not_follow(monkeypatch):
    seen = install_mock(monkeypatch, raw_content=lambda: httpx.Response(
        302, headers={"Location": "https://different.invalid/readme"}))
    repo = github.fetch_repo("https://github.com/example/portfolio")
    assert repo.readme() == ""
    assert len([r for r in seen if r.url.host == "raw.githubusercontent.com"]) == 1


def test_truncated_tree_not_graded(monkeypatch):
    seen = install_mock(monkeypatch, tree={**TREE, "truncated": True})
    with pytest.raises(github.GitHubError, match="too large"):
        github.fetch_repo("https://github.com/example/portfolio")
    assert [r.url.path for r in seen][-1].endswith("/git/trees/" + TREE_SHA)


@pytest.mark.parametrize("commit", ["not-a-sha", None])
def test_invalid_snapshot_ref_rejected(monkeypatch, commit):
    seen = install_mock(monkeypatch, commit=commit)
    with pytest.raises(github.GitHubError, match="incomplete"):
        github.fetch_repo("https://github.com/example/portfolio")
    assert len(seen) == 2


def test_not_found_clean_error(monkeypatch):
    seen = install_mock(monkeypatch, metadata_status=404)
    with pytest.raises(github.GitHubError, match="private"):
        github.fetch_repo("https://github.com/example/portfolio")
    assert len(seen) == 1


def test_real_evidence_routes_reject_private_without_credit(client, monkeypatch):
    h = signup(client)
    seen = install_mock(monkeypatch, info={"private": True, "visibility": "private", "default_branch": "main",
                                         "description": "fictional confidential content"})
    url = "https://github.com/example/portfolio"
    evidence = client.post("/api/evidence", headers=h, json={"type": "GitHub", "title": url})
    assert evidence.status_code == 422
    assert evidence.json()["detail"] == github.PUBLIC_ONLY_ERROR
    submission = client.post("/api/challenges/ml-api/submit", headers=h, json={"repo_url": url})
    assert submission.status_code == 422
    assert submission.json()["detail"] == github.PUBLIC_ONLY_ERROR
    assert client.get("/api/evidence", headers=h).json() == []
    assert client.get("/api/evaluations/latest", headers=h).status_code == 404
    assert not any("GitHub" in s["src"] for s in client.get("/api/skills", headers=h).json())
    assert [r.url.path for r in seen] == [BASE, BASE]
    assert "fictional confidential" not in evidence.text


def test_real_public_evidence_and_assessment_work_with_anonymous_raw(client, monkeypatch):
    h = signup(client)
    seen = install_mock(monkeypatch)
    url = "https://github.com/example/portfolio"
    evidence = client.post("/api/evidence", headers=h, json={"type": "GitHub", "title": url})
    assert evidence.status_code == 201
    assert "Python" in evidence.json()["sk"]
    assert evidence.json()["st"] == "Verified"
    submission = client.post("/api/challenges/ml-api/submit", headers=h, json={"repo_url": url})
    assert submission.status_code == 200
    assert 0 <= submission.json()["ev"]["o"] <= 100
    assert client.get("/api/evaluations/latest", headers=h).status_code == 200
    assert any(r.url.host == "raw.githubusercontent.com" for r in seen)
    assert not any("Authorization" in r.headers for r in seen if r.url.host == "raw.githubusercontent.com")
