
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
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
    db: Session = Depends(get_db)
):
    result, error = get_candidate_job_matches(
        db=db,
        candidate_id=candidate_id
    )

    if error == "Candidate not found":
        raise HTTPException(
            status_code=404,
            detail=error
        )

    if error == "Agent settings not found":
        raise HTTPException(
            status_code=404,
            detail=error
        )

    return result
