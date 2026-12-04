
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.schemas.candidate import CandidateCreate, CandidateUpdate


def create_candidate(
    db: Session,
    candidate_data: CandidateCreate,
    user_id: int,
):
    candidate = Candidate(
        **candidate_data.model_dump(),
        user_id=user_id,
    )

    db.add(candidate)
    db.commit()
    db.refresh(candidate)

    return candidate


def get_candidate_by_id(
    db: Session,
    candidate_id: int,
    user_id: int,
):
    return (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.user_id == user_id,
        )
        .first()
    )


def get_candidate_by_user_id(
    db: Session,
    user_id: int,
):
    return (
        db.query(Candidate)
        .filter(Candidate.user_id == user_id)
        .first()
    )


def get_candidate_by_email(db: Session, email: str):
    return (
        db.query(Candidate)
        .filter(Candidate.email == email)
        .first()
    )


def update_candidate(
    db: Session,
    candidate: Candidate,
    candidate_data: CandidateUpdate,
):
    updated_data = candidate_data.model_dump()

    for key, value in updated_data.items():
        setattr(candidate, key, value)

    db.commit()
    db.refresh(candidate)

    return candidate
