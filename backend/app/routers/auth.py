from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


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
