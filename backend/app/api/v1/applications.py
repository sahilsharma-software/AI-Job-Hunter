from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User

from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationResumeUpdate,
    ApplicationStatusUpdate,
    ApplicationStatusHistoryResponse,
    SubmissionConfirmation,
)

from app.services.application_service import (
    create_application,
    get_candidate_applications,
    update_application_resume,
    update_application_status,
    get_application_history,
    approve_application,
    reject_application,
    confirm_application_submitted,
)


router = APIRouter(
    prefix="/applications",
    tags=["Applications"],
)


def raise_application_error(error: ValueError):
    message = str(error)

    if message in {
        "Candidate not found",
        "Job not found",
        "Application not found",
    }:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=message,
        )

    conflict_messages = {
        "Application already exists for this job",
        "Cannot save an application for an inactive job",
        "Cannot approve an application for an inactive job",
        "Only pending applications can be approved",
        "Only pending applications can be rejected",
        "Application must be approved before submission confirmation",
        "Application is not in an approved state",
        "Agent settings not found",
        "Candidate does not meet the job experience requirement",
        "Job match score is below the candidate's minimum match score",
        "Resume can only be changed for SAVED or PENDING_APPROVAL applications",
        "Selected resume version is already assigned to this application",
    }

    if (
        message in conflict_messages
        or message.startswith("Invalid status transition:")
        or message.startswith("Job quality check failed:")
        or message.startswith("Job source '")
        or message.startswith("Daily application approval limit reached:")
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        )

    if message in {
        "Backend resume is not available",
        "AI resume is not available",
        "Choose either a resume version or a legacy resume type, not both",
        "Resume version not found or does not belong to this candidate",
    }:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=message,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=message,
    )


@router.post(
    "",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_application_endpoint(
    application_data: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_application(
            db,
            application_data,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)


@router.get(
    "/candidate/{candidate_id}",
    response_model=list[ApplicationResponse],
)
def get_candidate_applications_endpoint(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_candidate_applications(
            db,
            candidate_id,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)


@router.patch(
    "/{application_id}/resume",
    response_model=ApplicationResponse,
)
def update_application_resume_endpoint(
    application_id: int,
    update_data: ApplicationResumeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return update_application_resume(
            db,
            application_id,
            update_data.resume_version_id,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)


@router.patch(
    "/{application_id}/status",
    response_model=ApplicationResponse,
)
def update_application_status_endpoint(
    application_id: int,
    update_data: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return update_application_status(
            db,
            application_id,
            update_data,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)


@router.post(
    "/{application_id}/approve",
    response_model=ApplicationResponse,
)
def approve_application_endpoint(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return approve_application(
            db,
            application_id,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)


@router.post(
    "/{application_id}/reject",
    response_model=ApplicationResponse,
)
def reject_application_endpoint(
    application_id: int,
    notes: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return reject_application(
            db,
            application_id,
            current_user.id,
            notes,
        )
    except ValueError as error:
        raise_application_error(error)


@router.post(
    "/{application_id}/confirm-submission",
    response_model=ApplicationResponse,
)
def confirm_application_submitted_endpoint(
    application_id: int,
    confirmation_data: SubmissionConfirmation,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return confirm_application_submitted(
            db,
            application_id,
            confirmation_data,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)


@router.get(
    "/{application_id}/history",
    response_model=list[ApplicationStatusHistoryResponse],
)
def get_application_history_endpoint(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_application_history(
            db,
            application_id,
            current_user.id,
        )
    except ValueError as error:
        raise_application_error(error)