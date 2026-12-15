from threading import Lock

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
_demo_lock = Lock()


@router.post("/register", status_code=201)
def register(b: RegisterIn, db: Session = Depends(get_db)):
    email = b.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(name=b.name.strip(), email=email, password_hash=hash_password(b.password))
    db.add(user)
    db.commit()
    return {"token": create_token(user.id)}


@router.post("/login")
def login(b: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == b.email.strip().lower()))
    if not user or not verify_password(b.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {"token": create_token(user.id)}


@router.post("/demo", status_code=201)
def sample_workspace(db: Session = Depends(get_db)):
    from uuid import uuid4

    from ..config import settings
    from ..models import Evidence, Skill, TrackedOpportunity

    if not settings.demo:
        raise HTTPException(404, "Sample workspace is not enabled")
    # Isolate each anonymous demo; rate-limit creation rather than issue a shared login.
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import func

    with _demo_lock:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=1)
        count = db.scalar(select(func.count()).select_from(User).where(
            User.email.endswith("@example.invalid"), User.created_at >= cutoff))
        if count >= 90:
            raise HTTPException(429, "Sample workspace capacity reached. Please try again later.")
        user = User(name="Sample Student", email=f"{uuid4().hex}@example.invalid",
                    password_hash="demo-disabled", target_role="Data Analyst")
        db.add(user)
        db.flush()
        db.add_all([
            Skill(user_id=user.id, name="Python", level=57, confidence=65, sources=["Resume", "GitHub"]),
            Skill(user_id=user.id, name="SQL", level=40, confidence=35, sources=["Resume"]),
            Evidence(user_id=user.id, type="Resume", title="Sample profile (fictional)", skills=["Python", "SQL"],
                     status="Analyzed", strength="Low"),
            TrackedOpportunity(user_id=user.id, title="Data Analyst Intern (sample)", company="Example Studio",
                               posting_url="https://example.com/jobs/data", stage="Saved"),
        ])
        db.commit()
    return {"token": create_token(user.id)}
