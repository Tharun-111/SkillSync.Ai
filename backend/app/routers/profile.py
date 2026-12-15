from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..database import get_db
from ..github import GitHubError
from ..schemas import EvidenceIn, ProfileIn
from ..security import current_user
from ..services import (credit, extract_text, find_skills, github_skills, run_auto_apply, skill_dict,
                        user_skills)

router = APIRouter(tags=["profile"])
MAX_UPLOAD = 5 * 1024 * 1024


def me_dict(u: m.User) -> dict:
    return {"name": u.name, "email": u.email, "uni": u.uni, "year": u.year, "loc": u.loc,
            "bio": u.bio, "target": u.target_role}


def ev_dict(e: m.Evidence) -> dict:
    return {"id": e.id, "ty": e.type, "t": e.title, "sk": e.skills or [], "st": e.status, "str": e.strength}


@router.get("/me")
def get_me(user: m.User = Depends(current_user)):
    return me_dict(user)


@router.put("/me")
def update_me(b: ProfileIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in b.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return me_dict(user)


@router.get("/skills")
def skills(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    return sorted((skill_dict(s) for s in user_skills(db, user).values()), key=lambda s: -s["p"])


@router.get("/evidence")
def list_evidence(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(m.Evidence).where(m.Evidence.user_id == user.id).order_by(m.Evidence.id.desc()))
    return [ev_dict(e) for e in rows]


@router.post("/evidence", status_code=201)
def add_evidence(b: EvidenceIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    title = b.title.strip()
    if b.type == "GitHub":
        try:
            found = github_skills(title)
        except GitHubError as e:
            raise HTTPException(422, str(e))
        for name, n in found.items():
            credit(db, user, name, floor=min(60, 40 + 4 * n), source="GitHub")
        ev = m.Evidence(user_id=user.id, type="GitHub", title=title, skills=list(found), status="Verified",
                        strength="High" if len(found) >= 3 else "Medium")
        auto = run_auto_apply(db, user)
    else:  # projects and certificates need review before they count as verified evidence
        ev = m.Evidence(user_id=user.id, type=b.type, title=title, skills=list(find_skills(title)),
                        status="Needs review", strength="Low")
        auto = 0
    db.add(ev)
    db.commit()
    return {**ev_dict(ev), "auto": auto}


@router.post("/resume")
async def upload_resume(file: UploadFile = File(...), user: m.User = Depends(current_user),
                        db: Session = Depends(get_db)):
    name = file.filename or "resume.txt"
    if not name.lower().endswith((".pdf", ".docx", ".txt", ".md")):
        raise HTTPException(415, "Upload a PDF, DOCX or TXT file")
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File too large (max 5 MB)")
    try:
        found = find_skills(extract_text(name, data))
    except Exception:
        raise HTTPException(422, "Could not read this file")
    out = []
    for skill, n in found.items():  # resume claims are low-strength evidence: capped below "Intermediate"
        _, after = credit(db, user, skill, floor=min(45, 25 + 5 * n), source="Resume")
        out.append({"n": skill, "p": after})
    db.add(m.Evidence(user_id=user.id, type="Resume", title=name, skills=list(found),
                      status="Analyzed", strength="Low"))
    db.commit()
    return {"file": name, "skills": out}
