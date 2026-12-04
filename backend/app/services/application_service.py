
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.job import Job
from app.models.application import Application
from app.models.application_history import ApplicationStatusHistory
from app.models.agent_settings import AgentSettings

from app.services.matching_service import (
    validate_application_eligibility,
)

from app.services.resume_selection_service import (
    select_best_resume,
)


INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")


ALLOWED_STATUS_TRANSITIONS = {
    "SAVED": {"PENDING_APPROVAL"},
    "PENDING_APPROVAL": set(),
    "APPROVED": set(),
    "APPLIED": set(),
    "REJECTED": set(),
    "FAILED": {"SAVED"},
}


def get_india_day_utc_bounds():
    """Return today's India-local midnight and tomorrow's midnight in UTC."""
    india_now = datetime.now(INDIA_TIMEZONE)

    start_local = india_now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )

    end_local = start_local + timedelta(days=1)

    return (
        start_local.astimezone(timezone.utc),
        end_local.astimezone(timezone.utc),
    )


def get_daily_approved_application_count(
    db: Session,
    candidate_id: int,
):
    """Count applications approved during the current India-local day."""
    start_utc, end_utc = get_india_day_utc_bounds()

    return (
        db.query(func.count(Application.id))
        .filter(
            Application.candidate_id == candidate_id,
            Application.approved_at >= start_utc,
            Application.approved_at < end_utc,
        )
        .scalar()
    ) or 0


def add_status_history(
    db: Session,
    application_id: int,
    old_status: str | None,
    new_status: str,
    remarks: str | None = None,
):
    entry = ApplicationStatusHistory(
        application_id=application_id,
        old_status=old_status,
        new_status=new_status,
        remarks=remarks,
    )

    db.add(entry)


def _get_owned_candidate(
    db: Session,
    candidate_id: int,
    user_id: int,
):
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.user_id == user_id,
        )
        .first()
    )

    if not candidate:
        raise ValueError("Candidate not found")

    return candidate


def _get_owned_application(
    db: Session,
    application_id: int,
    user_id: int,
):
    application = (
        db.query(Application)
        .join(
            Candidate,
            Application.candidate_id == Candidate.id,
        )
        .filter(
            Application.id == application_id,
            Candidate.user_id == user_id,
        )
        .first()
    )

    if not application:
        raise ValueError("Application not found")

    return application


def create_application(
    db: Session,
    application_data,
    user_id: int,
):
    candidate = _get_owned_candidate(
        db,
        application_data.candidate_id,
        user_id,
    )

    job = (
        db.query(Job)
        .filter(Job.id == application_data.job_id)
        .first()
    )

    if not job:
        raise ValueError("Job not found")

    if not job.is_active:
        raise ValueError(
            "Cannot save an application for an inactive job"
        )

    existing = (
        db.query(Application)
        .filter(
            Application.candidate_id == candidate.id,
            Application.job_id == application_data.job_id,
        )
        .first()
    )

    if existing:
        raise ValueError(
            "Application already exists for this job"
        )

    # Respect the user's explicit resume selection.
    # Automatic selection runs only when resume_type is not provided.
    selected_resume_type = application_data.resume_type

    if selected_resume_type is None:
        selection = select_best_resume(
            db=db,
            candidate_id=candidate.id,
            job_id=job.id,
            user_id=user_id,
        )

        if selection["recommendation"] in {"backend", "ai"}:
            selected_resume_type = selection["recommendation"]

    if selected_resume_type == "backend":
        if not getattr(candidate, "backend_resume_path", None):
            raise ValueError("Backend resume is not available")

    elif selected_resume_type == "ai":
        if not getattr(candidate, "ai_resume_path", None):
            raise ValueError("AI resume is not available")

    application = Application(
        candidate_id=candidate.id,
        job_id=job.id,
        resume_type=selected_resume_type,
        notes=application_data.notes,
        status="SAVED",
        approval_status="NOT_REQUESTED",
    )

    try:
        db.add(application)
        db.flush()

        add_status_history(
            db,
            application.id,
            None,
            "SAVED",
            "Application created",
        )

        db.commit()
        db.refresh(application)

        return application

    except IntegrityError:
        db.rollback()
        raise ValueError(
            "Application already exists for this job"
        )

    except Exception:
        db.rollback()
        raise


def get_candidate_applications(
    db: Session,
    candidate_id: int,
    user_id: int,
):
    _get_owned_candidate(db, candidate_id, user_id)

    return (
        db.query(Application)
        .filter(Application.candidate_id == candidate_id)
        .order_by(Application.created_at.desc())
        .all()
    )


def update_application_status(
    db: Session,
    application_id: int,
    update_data,
    user_id: int,
):
    application = _get_owned_application(
        db,
        application_id,
        user_id,
    )

    old_status = application.status
    new_status = update_data.status

    allowed = ALLOWED_STATUS_TRANSITIONS.get(old_status, set())

    if new_status not in allowed:
        raise ValueError(
            f"Invalid status transition: {old_status} -> {new_status}"
        )

    if new_status == "PENDING_APPROVAL":
        validate_application_eligibility(
            db,
            application.candidate_id,
            application.job_id,
        )

    try:
        application.status = new_status

        if new_status == "PENDING_APPROVAL":
            application.approval_status = "PENDING"
            application.approved_at = None

        elif new_status == "SAVED":
            application.approval_status = "NOT_REQUESTED"
            application.approved_at = None
            application.applied_at = None
            application.external_application_id = None

        if update_data.notes is not None:
            application.notes = update_data.notes

        add_status_history(
            db,
            application.id,
            old_status,
            new_status,
            update_data.notes or (
                "Application reset to saved state"
                if new_status == "SAVED"
                else "Application approval requested"
            ),
        )

        db.commit()
        db.refresh(application)

        return application

    except Exception:
        db.rollback()
        raise


def approve_application(
    db: Session,
    application_id: int,
    user_id: int,
):
    initial_application = _get_owned_application(
        db,
        application_id,
        user_id,
    )

    candidate_id = initial_application.candidate_id

    try:
        # Serialize approvals belonging to the same candidate.
        candidate = (
            db.query(Candidate)
            .filter(
                Candidate.id == candidate_id,
                Candidate.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if not candidate:
            raise ValueError("Application not found")

        # Reload and lock the application after acquiring candidate lock.
        application = (
            db.query(Application)
            .filter(
                Application.id == application_id,
                Application.candidate_id == candidate_id,
            )
            .with_for_update()
            .populate_existing()
            .first()
        )

        if not application:
            raise ValueError("Application not found")

        if application.status != "PENDING_APPROVAL":
            raise ValueError(
                "Only pending applications can be approved"
            )

        validate_application_eligibility(
            db,
            application.candidate_id,
            application.job_id,
        )

        settings = (
            db.query(AgentSettings)
            .filter(
                AgentSettings.candidate_id == application.candidate_id
            )
            .first()
        )

        if not settings:
            raise ValueError("Agent settings not found")

        daily_limit = settings.daily_application_limit

        approved_today = get_daily_approved_application_count(
            db,
            application.candidate_id,
        )

        if approved_today >= daily_limit:
            raise ValueError(
                "Daily application approval limit reached: "
                f"{approved_today}/{daily_limit} approvals used "
                "for Asia/Kolkata today"
            )

        old_status = application.status

        application.approval_status = "APPROVED"
        application.approved_at = datetime.now(timezone.utc)
        application.status = "APPROVED"

        add_status_history(
            db,
            application.id,
            old_status,
            "APPROVED",
            "Application explicitly approved after eligibility "
            "and daily quota validation",
        )

        db.commit()
        db.refresh(application)

        return application

    except Exception:
        db.rollback()
        raise


def reject_application(
    db: Session,
    application_id: int,
    user_id: int,
    notes=None,
):
    application = _get_owned_application(
        db,
        application_id,
        user_id,
    )

    if application.status != "PENDING_APPROVAL":
        raise ValueError(
            "Only pending applications can be rejected"
        )

    try:
        old_status = application.status

        application.approval_status = "REJECTED"
        application.status = "REJECTED"

        if notes is not None:
            application.notes = notes

        add_status_history(
            db,
            application.id,
            old_status,
            "REJECTED",
            notes or "Application approval rejected",
        )

        db.commit()
        db.refresh(application)

        return application

    except Exception:
        db.rollback()
        raise


def confirm_application_submitted(
    db: Session,
    application_id: int,
    confirmation_data,
    user_id: int,
):
    application = _get_owned_application(
        db,
        application_id,
        user_id,
    )

    if application.approval_status != "APPROVED":
        raise ValueError(
            "Application must be approved before submission confirmation"
        )

    if application.status != "APPROVED":
        raise ValueError(
            "Application is not in an approved state"
        )

    try:
        old_status = application.status

        application.status = "APPLIED"
        application.applied_at = datetime.now(timezone.utc)

        if confirmation_data.external_application_id is not None:
            application.external_application_id = (
                confirmation_data.external_application_id
            )

        if confirmation_data.notes is not None:
            application.notes = confirmation_data.notes

        add_status_history(
            db,
            application.id,
            old_status,
            "APPLIED",
            confirmation_data.notes
            or "External submission confirmed by user",
        )

        db.commit()
        db.refresh(application)

        return application

    except Exception:
        db.rollback()
        raise


def get_application_history(
    db: Session,
    application_id: int,
    user_id: int,
):
    _get_owned_application(
        db,
        application_id,
        user_id,
    )

    return (
        db.query(ApplicationStatusHistory)
        .filter(
            ApplicationStatusHistory.application_id == application_id
        )
        .order_by(
            ApplicationStatusHistory.changed_at.asc(),
            ApplicationStatusHistory.id.asc(),
        )
        .all()
    )
