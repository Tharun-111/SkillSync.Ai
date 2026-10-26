"""Domain logic: skill credit, gap analysis, job matching, auto-apply, resume/GitHub parsing."""
import io
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .catalog import JOBS, RQ, ROLES, SKILL_KEYWORDS
from .config import settings
from .github import fetch_repo


def skill_dict(s: m.Skill) -> dict:
    return {"n": s.name, "p": s.level, "c": s.confidence, "src": list(s.sources or [])}


def user_skills(db: Session, user: m.User) -> dict:
    return {s.name: s for s in db.scalars(select(m.Skill).where(m.Skill.user_id == user.id))}


def credit(db: Session, user: m.User, name: str, *, floor: int = 0, delta: int = 0, source: str | None = None):
    """Raise a skill to at least `floor`, add `delta`, and record the evidence source."""
    s = db.scalar(select(m.Skill).where(m.Skill.user_id == user.id, m.Skill.name == name))
    if not s:
        s = m.Skill(user_id=user.id, name=name, level=0, confidence=0, sources=[])
        db.add(s)
    before = s.level or 0
    s.level = min(100, max(before, floor) + delta)
    srcs = list(s.sources or [])
    if source and source not in srcs:
        srcs.append(source)
    s.sources = srcs
    s.confidence = min(98, 20 + 25 * len(srcs) + s.level // 10) if srcs else 0
    db.flush()
    return before, s.level


def analyze(db: Session, user: m.User, role: str | None = None) -> dict:
    role = role or user.target_role
    if role not in ROLES:
        raise ValueError(role)
    sk = user_skills(db, user)
    rows = []
    for name, lvl in ROLES[role]["r"].items():
        s, req = sk.get(name), RQ[lvl]
        cur = s.level if s else 0
        rows.append({"n": name, "cur": cur, "req": req, "rl": lvl, "gap": max(0, req - cur),
                     "s": skill_dict(s) if s else None})
    rows.sort(key=lambda r: -r["gap"])
    k = 0
    for r in rows:
        if r["gap"] > 0:
            k += 1
            r["pri"] = k
        else:
            r["pri"] = "—"
    ready = round(sum(min(r["cur"] / r["req"], 1) for r in rows) / len(rows) * 100)
    return {"role": role, "rows": rows, "ready": ready}


def job_matches(db: Session, user: m.User) -> list:
    sk = user_skills(db, user)
    out = []
    for j in JOBS:
        v = [sk[n].level if n in sk else 0 for n in j["sk"]]
        out.append({**j, "m": round(sum(min(p / 60, 1) for p in v) / len(v) * 100),
                    "ok": [n for n, p in zip(j["sk"], v) if p >= 60],
                    "no": [n for n, p in zip(j["sk"], v) if p < 60]})
    return sorted(out, key=lambda x: -x["m"])


def app_dict(a: m.Application) -> dict:
    return {"id": a.id, "t": a.title, "co": a.company, "m": a.match, "how": a.how, "st": a.status,
            "at": a.created_at.strftime("%b %d, %Y %H:%M")}


def run_auto_apply(db: Session, user: m.User) -> int:
    """Apply to every job at/above the user's threshold, within the daily cap. Never re-applies to a role."""
    if not user.auto_on:
        return 0
    today = datetime.now(timezone.utc).date().isoformat()
    existing = db.scalars(select(m.Application).where(m.Application.user_id == user.id)).all()
    used = sum(1 for a in existing if a.how == "Auto" and a.day == today)
    have = {a.job_id for a in existing}
    n = 0
    for j in job_matches(db, user):
        if j["m"] < user.auto_min or used >= user.auto_cap or j["id"] in have:
            continue
        db.add(m.Application(user_id=user.id, job_id=j["id"], title=j["t"], company=j["co"],
                             match=j["m"], how="Auto", day=today))
        used += 1
        n += 1
    db.flush()
    return n


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    if name.endswith(".docx"):
        import docx
        return "\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs)
    return data.decode("utf-8", "ignore")


def find_skills(text: str) -> dict:
    out = {}
    for skill, pat in SKILL_KEYWORDS.items():
        n = len(re.findall(pat, text, re.I))
        if n:
            out[skill] = n
    return out


def github_skills(url: str) -> dict:
    """Skills evidenced by a public repo. Raises GitHubError if it can't be read."""
    if settings.eval_mode == "simulated":
        return find_skills(url) or {"Python": 1}
    repo = fetch_repo(url)
    text = " ".join([repo.desc, *repo.topics, *repo.languages, repo.readme()[:6000], *repo.paths[:400]])
    found = find_skills(text)
    if repo.match(r"(^|/)dockerfile$"):
        found.setdefault("Docker", 1)
    if "Python" in repo.languages:
        found.setdefault("Python", 3)
    return found
