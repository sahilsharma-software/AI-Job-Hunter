
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.schemas.job import JobCreate, JobResponse
from app.services import job_service


router = APIRouter(
    prefix="/jobs",
    tags=["Jobs"],
)


# CREATE JOB - ADMIN ONLY
@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
):
    try:
        return job_service.create_job(db, job_data)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job already exists or violates a database constraint.",
        )


# GET ALL JOBS - PUBLIC
@router.get(
    "/",
    response_model=list[JobResponse],
)
def get_all_jobs(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    company: str | None = Query(default=None, max_length=200),
    title: str | None = Query(default=None, max_length=300),
    location: str | None = Query(default=None, max_length=200),
    is_remote: bool | None = Query(default=None),
    employment_type: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    return job_service.get_all_jobs(
        db=db,
        skip=skip,
        limit=limit,
        company=company,
        title=title,
        location=location,
        is_remote=is_remote,
        employment_type=employment_type,
    )


# GET SINGLE JOB - PUBLIC
@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
):
    job = job_service.get_job_by_id(db, job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return job


# UPDATE JOB - ADMIN ONLY
@router.put(
    "/{job_id}",
    response_model=JobResponse,
)
def update_job(
    job_id: int,
    job_data: JobCreate,
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
):
    job = job_service.get_job_by_id(db, job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    try:
        return job_service.update_job(
            db=db,
            job=job,
            job_data=job_data,
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Updated job violates a database constraint.",
        )


# DELETE JOB - ADMIN ONLY
@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
):
    job = job_service.get_job_by_id(db, job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    job_service.delete_job(db, job)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
    )
