"""Public-only, read-only GitHub evidence client.

API metadata optionally uses the configured token; file reads use anonymous
raw HTTPS requests pinned to the same immutable commit as the file tree.
"""
import re
from urllib.parse import quote

import httpx

from .config import settings

URL_RE = re.compile(r"https?://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?", re.ASCII)
SHA_RE = re.compile(r"[0-9a-f]{40}", re.ASCII)
MAX_READ_BYTES = 20_000
PUBLIC_ONLY_ERROR = "Repository not found, or it is private"


class GitHubError(Exception):
    pass


def parse_repo(url: str):
    m = URL_RE.fullmatch(url.strip())
    if not m or any(part in {".", ".."} for part in m.groups()):
        raise GitHubError("Enter a public repository URL like https://github.com/owner/repo")
    return m.group(1), m.group(2)


def _client(*, api: bool):
    h = {"User-Agent": "skillsync-ai"}
    if api:
        h["Accept"] = "application/vnd.github+json"
        if settings.github_token:
            h["Authorization"] = f"Bearer {settings.github_token}"
    else:
        h["Accept-Encoding"] = "identity"
    # A repository alias or rename should not silently change the target.
    # Never forward a credential or evidence request to a redirected host.
    return httpx.Client(timeout=10, headers=h, follow_redirects=False)


class Repo:
    def __init__(self, owner, name, info, commit, paths, languages):
        self.owner, self.name = owner, name
        self.branch = info["default_branch"]
        self.commit = commit
        self.desc = info.get("description") or ""
        self.topics = info.get("topics") or []
        self.paths, self.languages = paths, languages
        self._pathset = set(paths)
        self._cache: dict[str, str] = {}

    def match(self, pattern):
        return [p for p in self.paths if re.search(pattern, p, re.I)]

    def read(self, path, limit=MAX_READ_BYTES):
        if limit <= 0 or path not in self._pathset:
            return ""
        if path not in self._cache:
            url = (f"https://raw.githubusercontent.com/{self.owner}/{self.name}/"
                   f"{self.commit}/{quote(path, safe='/')}")
            self._cache[path] = ""
            try:
                # Anonymous public raw content only, even if this installation
                # holds a token with private repository permissions.
                with _client(api=False) as c, c.stream("GET", url) as r:
                    if r.status_code == 200:
                        data = bytearray()
                        for chunk in r.iter_bytes(chunk_size=4096):
                            data.extend(chunk[:MAX_READ_BYTES - len(data)])
                            if len(data) >= MAX_READ_BYTES:
                                break
                        self._cache[path] = data.decode("utf-8", errors="replace")
            except httpx.HTTPError:
                pass  # a missing/unreadable file contributes no evidence
        return self._cache[path][:min(limit, MAX_READ_BYTES)]

    def text(self, files_pattern, max_files=4):
        return "\n".join(self.read(p) for p in self.match(files_pattern)[:max_files])

    def readme(self):
        return self.text(r"(^|/)readme(\.md|\.rst|\.txt)?$", 1)


def _regular_path(entry):
    if entry.get("type") != "blob" or entry.get("mode") not in {"100644", "100755"}:
        return False
    path = entry.get("path")
    return (isinstance(path, str) and not any(
        part in {"", ".", ".."} for part in path.split("/")
    ))


def fetch_repo(url: str) -> Repo:
    owner, name = parse_repo(url)
    base = f"https://api.github.com/repos/{owner}/{name}"
    try:
        with _client(api=True) as c:
            r = c.get(base)
            if r.status_code == 404:
                raise GitHubError(PUBLIC_ONLY_ERROR)
            r.raise_for_status()
            info = r.json()
            # Check visibility before any file tree, language, or content read.
            # Fail closed when privacy metadata is absent or inconsistent.
            if info.get("private") is not False or info.get("visibility", "public") != "public":
                raise GitHubError(PUBLIC_ONLY_ERROR)
            branch = info["default_branch"]
            if not isinstance(branch, str) or not branch:
                raise ValueError("missing default branch")
            ref = c.get(f"{base}/commits/{quote(branch, safe='')}")
            ref.raise_for_status()
            snapshot = ref.json()
            commit = snapshot["sha"]
            tree_sha = snapshot["commit"]["tree"]["sha"]
            if any(not isinstance(sha, str) or not SHA_RE.fullmatch(sha) for sha in (commit, tree_sha)):
                raise ValueError("invalid snapshot SHA")
            t = c.get(f"{base}/git/trees/{tree_sha}?recursive=1")
            t.raise_for_status()
            tree = t.json()
            if tree.get("truncated", False):
                raise GitHubError("Repository tree is too large for a complete evidence check")
            paths = [x["path"] for x in tree["tree"] if _regular_path(x)]
            langs = c.get(f"{base}/languages")
            language_data = langs.json() if langs.status_code == 200 else {}
            languages = list(language_data) if isinstance(language_data, dict) else []
    except httpx.HTTPError as e:
        raise GitHubError(f"Could not reach GitHub ({e.__class__.__name__}). Try again shortly.") from None
    except (AttributeError, KeyError, TypeError, ValueError):
        raise GitHubError("GitHub returned incomplete repository metadata. Try again shortly.") from None
    return Repo(owner, name, info, commit, paths, languages)
