"""Read-only, allowlisted employer boards. No user data goes to job sources."""
import asyncio
import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

import httpx

CHECK_SECONDS = 120
HARD_TIMEOUT = 8
SOURCE_LIMIT = 8
MAX_BYTES = 2_000_000

@dataclass(frozen=True)
class Board:
    source: str
    slug: str
    company: str
    domains: tuple[str, ...]

BOARDS = {
    "stripe": Board("Greenhouse", "stripe", "Stripe", ("stripe.com",)),
    "twilio": Board("Greenhouse", "twilio", "Twilio", ("twilio.com",)),
    "elastic": Board("Greenhouse", "elastic", "Elastic", ("jobs.elastic.co", "www.elastic.co")),
    "mongodb": Board("Greenhouse", "mongodb", "MongoDB", ("www.mongodb.com",)),
    "druva": Board("Greenhouse", "druva", "Druva", ("www.druva.com",)),
    "rubrik": Board("Greenhouse", "rubrik", "Rubrik", ("www.rubrik.com",)),
    "sprinto": Board("Lever", "Sprinto", "Sprinto", ("jobs.lever.co",)),
}

ROLE_KEYWORDS = {
    "Machine Learning Engineer": ("machine learning", "artificial intelligence", "ml engineer", "ai engineer", "mlops", "applied scientist"),
    "Data Scientist": ("data scien", "applied scientist", "machine learning", "statistic", "analytics"),
    "Backend Developer": ("backend", "back end", "software engineer", "software developer", "platform engineer", "api"),
    "Data Analyst": ("data analy", "analytics", "business intelligence", "business analyst", "reporting"),
    "Full-Stack Developer": ("full stack", "fullstack", "software engineer", "software developer", "frontend", "front end", "backend"),
}

INDIA = ("india", "chennai", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai",
         "new delhi", "noida", "gurgaon", "gurugram", "ahmedabad", "kolkata", "kochi",
         "trivandrum", "thiruvananthapuram", "coimbatore", "jaipur")


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _text(value, max_chars):
    return " ".join(value.split())[:max_chars] if isinstance(value, str) else ""


def _url(value, board):
    if not isinstance(value, str) or len(value) > 500 or any(ord(c) < 33 for c in value):
        return ""
    try:
        u = urlsplit(value)
        hosts = set(board.domains)
        hosts.update(("boards.greenhouse.io", "job-boards.greenhouse.io") if board.source == "Greenhouse" else ("jobs.lever.co",))
        if (u.scheme != "https" or u.netloc.lower() not in hosts or u.username or u.password
                or "\\" in value or len(u.path) < 2):
            return ""
        if u.hostname in {"jobs.lever.co", "boards.greenhouse.io", "job-boards.greenhouse.io"}:
            segment = u.path.split("/")[1]
            if segment.lower() != board.slug.lower() or len(u.path.split("/")) < 3:
                return ""
        return urlunsplit((u.scheme, u.netloc.lower(), u.path, u.query, ""))
    except ValueError:
        return ""


def _normalize(board, payload):
    rows = payload.get("jobs") if board.source == "Greenhouse" and isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("Unexpected board data")
    result = []
    for row in rows[:3500]:
        if not isinstance(row, dict):
            continue
        if board.source == "Greenhouse":
            # Greenhouse can also list prospect posts, which are not openings.
            if not row.get("internal_job_id"):
                continue
            loc = row.get("location") or {}
            locations = [_text(loc.get("name"), 140)] if isinstance(loc, dict) else []
            work = ""
            title, url = row.get("title"), row.get("absolute_url")
        else:
            categories = row.get("categories") or {}
            if not isinstance(categories, dict):
                continue
            all_locations = categories.get("allLocations")
            locations = [_text(v, 100) for v in all_locations[:8]] if isinstance(all_locations, list) else []
            if not locations:
                locations = [_text(categories.get("location"), 140)]
            work = _text(row.get("workplaceType"), 30)
            title, url = row.get("text"), row.get("hostedUrl")
        title, url = _text(title, 150), _url(url, board)
        if not title or not url:
            continue
        key = row.get("id")
        if not isinstance(key, (int, str)):
            continue
        location = " · ".join(dict.fromkeys(v for v in locations if v))[:240]
        result.append({"id": f"{board.source.lower()}:{board.slug}:{str(key)[:80]}",
                       "title": title, "company": board.company, "location": location,
                       "workplace": work, "posting_url": url, "source": board.source,
                       "internship": bool(re.search(r"\b(?:intern|internship|co-op|co op)\b", title, re.I))})
    return result


def active_boards():
    selected = os.getenv("SKILLSYNC_LIVE_JOB_BOARDS", ",".join(BOARDS))
    keys = dict.fromkeys(k.strip().lower() for k in selected.split(","))
    return tuple(BOARDS[k] for k in list(keys)[:SOURCE_LIMIT] if k in BOARDS)


async def _fetch(client, board):
    if board.source == "Greenhouse":
        endpoint = f"https://boards-api.greenhouse.io/v1/boards/{board.slug}/jobs"
    else:
        endpoint = f"https://api.lever.co/v0/postings/{board.slug}?mode=json"
    try:
        async with asyncio.timeout(HARD_TIMEOUT):
            async with client.stream("GET", endpoint) as response:
                if response.status_code != 200:
                    return board, None
                buf = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=65536):
                    if len(buf) + len(chunk) > MAX_BYTES:
                        return board, None
                    buf.extend(chunk)
            return board, _normalize(board, json.loads(buf))
    except (TimeoutError, httpx.HTTPError, ValueError):
        return board, None


_snapshot = None
_refresh = None


async def _refresh_boards(boards):
    global _snapshot
    async with httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(5, connect=3),
                                 limits=httpx.Limits(max_connections=SOURCE_LIMIT),
                                 headers={"Accept": "application/json", "User-Agent": "SkillSync-job-board-reader/1.0"}) as client:
        values = await asyncio.gather(*(_fetch(client, b) for b in boards))
    rows, sources, seen, seen_urls = [], [], set(), set()
    for board, result in values:
        sources.append({"company": board.company, "source": board.source,
                        "status": "checked" if result is not None else "unavailable"})
        for item in result or []:
            if item["id"] not in seen and item["posting_url"] not in seen_urls:
                rows.append(item)
                seen.add(item["id"])
                seen_urls.add(item["posting_url"])
    _snapshot = (boards, time.monotonic(), _now(), rows, sources)
    return _snapshot


async def snapshot():
    """One shared refresh per server worker, no stale postings when a source fails."""
    global _refresh
    boards = active_boards()
    if _snapshot and _snapshot[0] == boards and time.monotonic() - _snapshot[1] < CHECK_SECONDS:
        return _snapshot[2:]
    if _refresh is None or _refresh.done():
        _refresh = asyncio.create_task(_refresh_boards(boards))
    return (await asyncio.shield(_refresh))[2:]


def region_matches(location, place):
    filter_text = location.casefold()
    return any(re.search(r"\b" + re.escape(v) + r"\b", place) for v in INDIA) if filter_text == "india" else filter_text in place


def find_postings(rows, *, role, query="", location="", internships_only=False, target_only=True):
    aliases = ROLE_KEYWORDS.get(role, ())
    ranked = []
    for item in rows:
        title = re.sub(r"[-/]", " ", item["title"]).casefold()
        place = item["location"].casefold()
        haystack = (title + " " + item["company"].casefold()).strip()
        if query and not all(word.casefold() in haystack for word in query.split()):
            continue
        if internships_only and not item["internship"]:
            continue
        if location and not region_matches(location, place):
            continue
        match = next((alias for alias in aliases if alias in title), None)
        if target_only and not query and not match:
            continue
        ranked.append((bool(match), item["internship"], title, item["company"], {**item,
                       "target_title_match": bool(match)}))
    ranked.sort(key=lambda row: (-int(row[0]), -int(row[1]), row[2], row[3]))
    return [row[-1] for row in ranked[:30]], len(ranked)
