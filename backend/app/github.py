"""Minimal read-only GitHub client used to turn public repositories into evidence."""
import re

import httpx

from .config import settings

URL_RE = re.compile(r"^https?://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")


class GitHubError(Exception):
    pass


def parse_repo(url: str):
    m = URL_RE.match(url.strip())
    if not m:
        raise GitHubError("Enter a public repository URL like https://github.com/owner/repo")
    return m.group(1), m.group(2)


def _client():
    h = {"Accept": "application/vnd.github+json", "User-Agent": "skillsync-ai"}
    if settings.github_token:
        h["Authorization"] = f"Bearer {settings.github_token}"
    return httpx.Client(timeout=10, headers=h, follow_redirects=True)


class Repo:
    def __init__(self, owner, name, info, paths, languages):
        self.owner, self.name = owner, name
        self.branch = info.get("default_branch", "main")
        self.desc = info.get("description") or ""
        self.topics = info.get("topics") or []
        self.paths, self.languages = paths, languages
        self._cache = {}

    def match(self, pattern):
        return [p for p in self.paths if re.search(pattern, p, re.I)]

    def read(self, path, limit=20000):
        if path not in self._cache:
            url = f"https://raw.githubusercontent.com/{self.owner}/{self.name}/{self.branch}/{path}"
            try:
                with _client() as c:
                    r = c.get(url)
                self._cache[path] = r.text[:limit] if r.status_code == 200 else ""
            except httpx.HTTPError:
                self._cache[path] = ""
        return self._cache[path]

    def text(self, files_pattern, max_files=4):
        return "\n".join(self.read(p) for p in self.match(files_pattern)[:max_files])

    def readme(self):
        return self.text(r"(^|/)readme(\.md|\.rst|\.txt)?$", 1)


def fetch_repo(url: str) -> Repo:
    owner, name = parse_repo(url)
    base = f"https://api.github.com/repos/{owner}/{name}"
    try:
        with _client() as c:
            r = c.get(base)
            if r.status_code == 404:
                raise GitHubError("Repository not found, or it is private")
            r.raise_for_status()
            info = r.json()
            t = c.get(f"{base}/git/trees/{info['default_branch']}?recursive=1")
            t.raise_for_status()
            paths = [x["path"] for x in t.json().get("tree", []) if x["type"] == "blob"]
            langs = c.get(f"{base}/languages")
            languages = list(langs.json()) if langs.status_code == 200 else []
    except httpx.HTTPError as e:
        raise GitHubError(f"Could not reach GitHub ({e.__class__.__name__}). Try again shortly.")
    return Repo(owner, name, info, paths, languages)
