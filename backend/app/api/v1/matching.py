
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.candidate import Candidate
from app.models.user import User
from app.schemas.matching import MatchingResponse
from app.services.matching_service import get_candidate_job_matches


router = APIRouter(
    prefix="/matching",
    tags=["Matching"]
)


@router.get(
    "/{candidate_id}",
    response_model=MatchingResponse
)
def get_job_matches(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify that the candidate belongs to the authenticated user.
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.user_id == current_user.id,
        )
        .first()
    )

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found.",
        )

    result, error = get_candidate_job_matches(
        db=db,
        candidate_id=candidate_id,
    )

    if error == "Candidate not found":
        raise HTTPException(
            status_code=404,
            detail=error,
        )

    if error == "Agent settings not found":
        raise HTTPException(
            status_code=404,
            detail=error,
        )

    return result
