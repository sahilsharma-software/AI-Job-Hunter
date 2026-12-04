from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.resume_service import upload_candidate_resume


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)


@router.post("/{candidate_id}/{resume_type}")
async def upload_resume(
    candidate_id: int,
    resume_type: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await upload_candidate_resume(
            db=db,
            candidate_id=candidate_id,
            resume_type=resume_type,
            upload=file,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ValueError as exc:
        message = str(exc)

        if message == "Resume file must not exceed 5 MB.":
            status_code = 413

        elif message == "Only PDF files are allowed.":
            status_code = 415

        else:
            status_code = 400

        raise HTTPException(
            status_code=status_code,
            detail=message,
        )

    finally:
        await file.close()