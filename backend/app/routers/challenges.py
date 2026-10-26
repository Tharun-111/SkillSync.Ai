from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..catalog import CHALLENGES, CRIT
from ..database import get_db
from ..evaluator import evaluate
from ..github import GitHubError
from ..schemas import SubmitIn
from ..security import current_user
from ..services import analyze, credit, run_auto_apply

router = APIRouter(tags=["challenges"])
PUBLIC = ("id", "t", "d", "h", "sk", "obj", "req", "out")


def _find(cid):
    c = next((c for c in CHALLENGES if c["id"] == cid), None)
    if not c:
        raise HTTPException(404, "Challenge not found")
    return c


def _public(c, why=None, done=None):
    return {**{k: c[k] for k in PUBLIC}, "crit": CRIT, "why": why or c["why"], "done": done}


@router.get("/challenges")
def list_challenges(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    a = analyze(db, user)
    pri = {r["n"]: r["pri"] for r in a["rows"] if r["gap"] > 0}
    best = {}
    for s in db.scalars(select(m.Submission).where(m.Submission.user_id == user.id)):
        best[s.challenge_id] = max(best.get(s.challenge_id, 0), s.score)
    out = []
    for c in CHALLENGES:
        hits = sorted((pri[s], s) for s in c["sk"] if s in pri)
        why = f"Targets your #{hits[0][0]} gap ({hits[0][1]}) for {a['role']}." if hits else None
        out.append((hits[0][0] if hits else 99, _public(c, why, {"score": best[c["id"]]} if c["id"] in best else None)))
    return [c for _, c in sorted(out, key=lambda x: x[0])]


@router.get("/challenges/{cid}")
def get_challenge(cid: str, user: m.User = Depends(current_user)):
    return _public(_find(cid))


@router.post("/challenges/{cid}/submit")
def submit(cid: str, b: SubmitIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _find(cid)
    try:
        ev = evaluate(c, b.repo_url.strip())
    except GitHubError as e:
        raise HTTPException(422, str(e))
    ups = []
    if ev["o"] >= 50:  # below 50% there is not enough evidence to credit skills
        for name, d in c["up"].items():
            before, after = credit(db, user, name, delta=round(d * ev["o"] / 100 * 1.2), source="Assessment")
            ups.append({"n": name, "a": before, "b": after})
        db.add(m.Evidence(user_id=user.id, type="Assessment", title=f'{c["t"]} · {ev["o"]}%', skills=list(c["up"]),
                          status="Verified", strength="High" if ev["o"] >= 75 else "Medium"))
    auto = run_auto_apply(db, user)
    db.add(m.Submission(user_id=user.id, challenge_id=cid, repo_url=b.repo_url.strip(), notes=b.notes,
                        score=ev["o"], feedback=ev, ups=ups, auto_count=auto))
    db.commit()
    return {"id": cid, "t": c["t"], "ev": ev, "ups": ups, "auto": auto}


@router.get("/evaluations/{ref}")
def get_evaluation(ref: str, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(m.Submission).where(m.Submission.user_id == user.id).order_by(m.Submission.id.desc())
    if ref != "latest":
        q = q.where(m.Submission.challenge_id == ref)
    s = db.scalars(q).first()
    if not s:
        raise HTTPException(404, "No submissions yet")
    return {"id": s.challenge_id, "t": _find(s.challenge_id)["t"], "ev": s.feedback, "ups": s.ups, "auto": s.auto_count}
