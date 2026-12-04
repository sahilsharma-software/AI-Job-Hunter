from sqlalchemy.orm import Session

from app.models.agent_settings import AgentSettings
from app.models.candidate import Candidate
from app.schemas.agent_settings import (
    AgentSettingsCreate,
    AgentSettingsUpdate,
)


def create_agent_settings(
    db: Session,
    settings_data: AgentSettingsCreate,
):
    settings = AgentSettings(
        **settings_data.model_dump()
    )

    try:
        db.add(settings)
        db.commit()
        db.refresh(settings)
        return settings

    except Exception:
        db.rollback()
        raise


def get_agent_settings_by_candidate_id(
    db: Session,
    candidate_id: int,
    user_id: int,
):
    """
    Return settings only when the candidate belongs to the given user.
    """

    return (
        db.query(AgentSettings)
        .join(
            Candidate,
            AgentSettings.candidate_id == Candidate.id,
        )
        .filter(
            AgentSettings.candidate_id == candidate_id,
            Candidate.user_id == user_id,
        )
        .first()
    )


def update_agent_settings(
    db: Session,
    settings: AgentSettings,
    settings_data: AgentSettingsUpdate,
):
    # Update only fields explicitly supplied by the client.
    updated_data = settings_data.model_dump(
        exclude_unset=True
    )

    for key, value in updated_data.items():
        setattr(settings, key, value)

    try:
        db.commit()
        db.refresh(settings)
        return settings

    except Exception:
        db.rollback()
        raise