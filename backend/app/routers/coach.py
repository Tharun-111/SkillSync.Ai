import os
import time
from collections import Counter
from threading import Lock
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from .. import coach, models
from ..config import settings
from ..database import get_db
from ..security import current_user
from ..services import analyze

router = APIRouter(prefix="/coach", tags=["coach"])
_usage = Counter()
_day = None
_lock = Lock()


class PlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: Literal["local", "openai", "gemini", "anthropic", "openrouter"] = "local"
    task: Literal["roadmap", "project", "interview", "applications"] = "roadmap"
    consent: StrictBool = False


def enabled(provider, user):
    allowed = {e.strip().lower() for e in os.getenv("COACH_ALLOWED_EMAILS", "").split(",") if e.strip()}
    if settings.demo or user.email.lower() not in allowed:
        return None
    return coach.configured(provider)


def reserve(uid):
    global _day
    today = int(time.time()) // 86400
    with _lock:
        if _day != today:
            _usage.clear()
            _day = today
        if _usage[uid] >= 8 or _usage["total"] >= 30:
            raise HTTPException(429, "Cloud coaching limit reached today. Choose the local planner.")
        _usage[uid] += 1
        _usage["total"] += 1


@router.get("/models")
def list_models(user: models.User = Depends(current_user)):
    return [{"id": "local", "label": "Local planner (no cloud)", "available": True}] + [
        {"id": provider, "label": entry[0], "available": bool(enabled(provider, user))}
        for provider, entry in coach.PROVIDERS.items()
    ]


@router.post("/plan")
def plan(body: PlanIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    context = coach.context_for(analyze(db, user))
    if body.model == "local":
        return {"model": "local", "plan": coach.local_plan(body.task, context)}
    if not body.consent:
        raise HTTPException(422, "Allow sharing the target role and skill scores to use a cloud model.")
    config = enabled(body.model, user)
    if config is None:
        raise HTTPException(409, "That cloud model is not enabled for this account. Choose the local planner.")
    reserve(user.id)
    try:
        output = coach.provider_plan(body.model, config, body.task, context)
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError, AttributeError):
        raise HTTPException(502, "The selected model did not return a plan. Try later or choose the local planner.") from None
    return {"model": body.model, "plan": output}
