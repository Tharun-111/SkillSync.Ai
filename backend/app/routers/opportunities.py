"""Track employer postings without submitting anything or fetching the posted URL."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import TrackedOpportunity, User
from ..schemas import OpportunityIn, OpportunityOut
from ..security import current_user

router = APIRouter(prefix="/opportunities", tags=["opportunity tracker"])


def lookup(db: Session, user_id: int, opportunity_id: int) -> TrackedOpportunity:
    record = db.scalar(select(TrackedOpportunity).where(
        TrackedOpportunity.id == opportunity_id, TrackedOpportunity.user_id == user_id,
    ))
    if record is None:
        raise HTTPException(404, "Opportunity not found")
    return record


def present(record: TrackedOpportunity) -> dict:
    return {"id": record.id, "title": record.title, "company": record.company,
            "posting_url": record.posting_url, "stage": record.stage}


def save(db: Session, record: TrackedOpportunity, body: OpportunityIn) -> dict:
    record.title = body.title
    record.company = body.company
    record.posting_url = str(body.posting_url)
    record.stage = body.stage
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That posting link is already in your tracker") from None
    return present(record)


@router.get("", response_model=list[OpportunityOut])
def list_opportunities(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(TrackedOpportunity).where(
        TrackedOpportunity.user_id == user.id,
    ).order_by(TrackedOpportunity.id.desc()))
    return [present(row) for row in rows]


@router.post("", response_model=OpportunityOut, status_code=201)
def create_opportunity(body: OpportunityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    record = TrackedOpportunity(user_id=user.id)
    db.add(record)
    return save(db, record, body)


@router.put("/{opportunity_id}", response_model=OpportunityOut)
def update_opportunity(opportunity_id: int, body: OpportunityIn,
                       user: User = Depends(current_user), db: Session = Depends(get_db)):
    return save(db, lookup(db, user.id, opportunity_id), body)


@router.delete("/{opportunity_id}", status_code=204)
def delete_opportunity(opportunity_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(lookup(db, user.id, opportunity_id))
    db.commit()
    return Response(status_code=204)
