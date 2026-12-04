
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.resume_selection import ResumeSelectionResponse
from app.services.resume_selection_service import select_best_resume


router = APIRouter(
    prefix="/resume-selection",
    tags=["Resume Selection"],
)


@router.get(
    "/{candidate_id}/{job_id}",
    response_model=ResumeSelectionResponse,
)
def get_resume_recommendation(
    candidate_id: int,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return select_best_resume(
            db=db,
            candidate_id=candidate_id,
            job_id=job_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
