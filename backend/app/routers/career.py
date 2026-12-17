from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import live_jobs, models as m
from ..config import settings
from ..catalog import JOBS, ROLES
from ..database import get_db
from ..schemas import ApplyIn, AutoIn, TargetIn
from ..security import current_user
from ..services import analyze, app_dict, job_matches, run_auto_apply

router = APIRouter(tags=["career"])


def auto_dict(u: m.User) -> dict:
    return {"on": u.auto_on, "min": u.auto_min, "cap": u.auto_cap}


@router.get("/roles")
def roles(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"name": n, "d": r["d"], "req": list(r["r"].items()), "ready": analyze(db, user, n)["ready"]}
            for n, r in ROLES.items()]


@router.put("/target")
def set_target(b: TargetIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.role not in ROLES:
        raise HTTPException(422, "Unknown role")
    user.target_role = b.role
    db.commit()
    return {"target": user.target_role}


@router.get("/analysis")
def get_analysis(role: str | None = None, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    if role and role not in ROLES:
        raise HTTPException(422, "Unknown role")
    return analyze(db, user, role)


@router.get("/jobs")
def jobs(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    return job_matches(db, user)


@router.get("/jobs/recommendations")
async def live_recommendations(
    q: str = Query(default="", max_length=100),
    location: str = Query(default="", max_length=80),
    internships_only: bool = False,
    target_only: bool = True,
    user: m.User = Depends(current_user),
):
    if settings.demo:
        raise HTTPException(404, "Live jobs are not enabled in the sample workspace")
    checked_at, rows, sources = await live_jobs.snapshot()
    results, count = live_jobs.find_postings(
        rows, role=user.target_role, query=q, location=location.strip(),
        internships_only=internships_only, target_only=target_only,
    )
    return {"checked_at": checked_at, "sources": sources, "jobs": results, "total": count,
            "refresh_seconds": live_jobs.CHECK_SECONDS}


@router.get("/auto-apply")
def get_auto(user: m.User = Depends(current_user)):
    return auto_dict(user)


@router.put("/auto-apply")
def set_auto(b: AutoIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on is not None:
        user.auto_on = b.on
    if b.min is not None:
        user.auto_min = b.min
    if b.cap is not None:
        user.auto_cap = b.cap
    applied = run_auto_apply(db, user)
    db.commit()
    return {"settings": auto_dict(user), "applied": applied}


@router.get("/applications")
def applications(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(m.Application).where(m.Application.user_id == user.id).order_by(m.Application.id.desc()))
    return [app_dict(a) for a in rows]


@router.post("/applications", status_code=201)
def apply(b: ApplyIn, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    job = next((j for j in job_matches(db, user) if j["id"] == b.job_id), None)
    if not job:
        raise HTTPException(404, "Job not found")
    if db.scalar(select(m.Application).where(m.Application.user_id == user.id, m.Application.job_id == b.job_id)):
        raise HTTPException(409, "You have already applied to this job")
    a = m.Application(user_id=user.id, job_id=job["id"], title=job["t"], company=job["co"], match=job["m"],
                      how="Manual", day="")
    db.add(a)
    db.commit()
    return app_dict(a)


@router.post("/applications/{app_id}/withdraw")
def withdraw(app_id: int, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(m.Application, app_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Application not found")
    a.status = "Withdrawn"
    db.commit()
    return app_dict(a)
