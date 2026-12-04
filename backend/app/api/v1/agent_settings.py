from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.candidate import Candidate
from app.models.user import User
from app.schemas.agent_settings import (
    AgentSettingsCreate,
    AgentSettingsUpdate,
    AgentSettingsResponse,
)
from app.services import agent_settings_service


router = APIRouter(
    prefix="/agent-settings",
    tags=["Agent Settings"],
)


@router.post(
    "/",
    response_model=AgentSettingsResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_settings(
    settings_data: AgentSettingsCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only the authenticated user's candidate can own these settings.
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == settings_data.candidate_id,
            Candidate.user_id == current_user.id,
        )
        .first()
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found.",
        )

    existing_settings = (
        agent_settings_service.get_agent_settings_by_candidate_id(
            db,
            settings_data.candidate_id,
            current_user.id,
        )
    )

    if existing_settings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Agent settings already exist for this candidate.",
        )

    try:
        return agent_settings_service.create_agent_settings(
            db,
            settings_data,
        )

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create agent settings due to a database constraint.",
        )


@router.get(
    "/{candidate_id}",
    response_model=AgentSettingsResponse,
)
def get_settings(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # The service query also verifies ownership.
    settings = (
        agent_settings_service.get_agent_settings_by_candidate_id(
            db,
            candidate_id,
            current_user.id,
        )
    )

    if settings is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent settings not found.",
        )

    return settings


@router.put(
    "/{candidate_id}",
    response_model=AgentSettingsResponse,
)
def update_settings(
    candidate_id: int,
    settings_data: AgentSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = (
        agent_settings_service.get_agent_settings_by_candidate_id(
            db,
            candidate_id,
            current_user.id,
        )
    )

    if settings is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent settings not found.",
        )

    try:
        return agent_settings_service.update_agent_settings(
            db,
            settings,
            settings_data,
        )

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not update agent settings.",
        )