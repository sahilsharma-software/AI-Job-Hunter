
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
)
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User

from app.schemas.resume_library import (
    ResumeLibraryResponse,
    ResumeLibraryUpdate,
    ResumeVersionResponse,
)

from app.services.resume_library_service import (
    create_library_resume,
    list_library_resumes,
    update_library_resume,
    add_resume_version,
    get_resume_versions,
)

from app.services.resume_service import upload_candidate_resume


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)


# ---------------------------------------------------------
# Resume Library endpoints
# These must remain above the legacy dynamic upload route.
# ---------------------------------------------------------

@router.get(
    "/library/{candidate_id}",
    response_model=list[ResumeLibraryResponse],
)
def list_resumes_endpoint(
    candidate_id: int,
    include_archived: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return list_library_resumes(
            db=db,
            candidate_id=candidate_id,
            user_id=current_user.id,
            include_archived=include_archived,
        )

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/library/{candidate_id}",
    response_model=ResumeLibraryResponse,
    status_code=201,
)
async def create_library_resume_endpoint(
    candidate_id: int,
    name: str = Form(..., min_length=1, max_length=200),
    category: str = Form(default="general", min_length=1, max_length=100),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await create_library_resume(
            db=db,
            candidate_id=candidate_id,
            user_id=current_user.id,
            name=name,
            category=category,
            upload=file,
        )

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except ValueError as exc:
        message = str(exc)
        status_code = (
            413 if "must not exceed 5 MB" in message
            else 415 if "Only PDF" in message
            else 400
        )
        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from exc

    finally:
        await file.close()


@router.patch(
    "/library/{candidate_id}/{resume_id}",
    response_model=ResumeLibraryResponse,
)
def update_library_resume_endpoint(
    candidate_id: int,
    resume_id: int,
    update_data: ResumeLibraryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    changes = update_data.model_dump(exclude_unset=True)

    if any(value is None for value in changes.values()):
        raise HTTPException(
            status_code=422,
            detail="Explicit null values are not allowed.",
        )

    if not changes:
        raise HTTPException(
            status_code=422,
            detail="At least one field must be provided.",
        )

    try:
        return update_library_resume(
            db=db,
            candidate_id=candidate_id,
            resume_id=resume_id,
            user_id=current_user.id,
            update_data=changes,
        )

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/library/{candidate_id}/{resume_id}/versions",
    response_model=list[ResumeVersionResponse],
)
def get_resume_versions_endpoint(
    candidate_id: int,
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_resume_versions(
            db=db,
            candidate_id=candidate_id,
            resume_id=resume_id,
            user_id=current_user.id,
        )

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/library/{candidate_id}/{resume_id}/versions",
    response_model=ResumeLibraryResponse,
)
async def add_resume_version_endpoint(
    candidate_id: int,
    resume_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await add_resume_version(
            db=db,
            candidate_id=candidate_id,
            resume_id=resume_id,
            user_id=current_user.id,
            upload=file,
        )

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    except ValueError as exc:
        message = str(exc)
        status_code = (
            413 if "must not exceed 5 MB" in message
            else 415 if "Only PDF" in message
            else 400
        )
        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from exc

    finally:
        await file.close()


# ---------------------------------------------------------
# Legacy upload endpoint — retained for backward compatibility.
# ---------------------------------------------------------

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
