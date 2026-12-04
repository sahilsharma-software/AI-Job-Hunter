
from sqlalchemy import (
    Column,
    Integer,
    Boolean,
    Float,
    JSON,
    DateTime,
    ForeignKey,
    func,
)
from app.core.database import Base


class AgentSettings(Base):
    __tablename__ = "agent_settings"

    id = Column(Integer, primary_key=True, index=True)

    candidate_id = Column(
        Integer,
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    auto_submit_enabled = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    # No application-level default: candidate must choose this.
    daily_application_limit = Column(
        Integer,
        nullable=False,
    )

    minimum_match_score = Column(
        Float,
        nullable=False,
        default=75.0,
    )

    require_approval_for_unknown_questions = Column(
        Boolean,
        nullable=False,
        default=True,
    )

    allowed_job_sources = Column(
        JSON,
        nullable=False,
        default=list,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
