
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Application(Base):
    __tablename__ = "applications"

    __table_args__ = (
        UniqueConstraint(
            "candidate_id",
            "job_id",
            name="uq_application_candidate_job",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    candidate_id = Column(
        Integer,
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    job_id = Column(
        Integer,
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status = Column(
        String(50),
        nullable=False,
        default="SAVED",
        server_default="SAVED",
    )

    # Legacy field retained for backward compatibility.
    resume_type = Column(
        String(50),
        nullable=True,
    )

    # Exact immutable resume version selected for this application.
    resume_version_id = Column(
        Integer,
        ForeignKey("resume_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    external_application_id = Column(
        String(300),
        nullable=True,
    )

    applied_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    approval_status = Column(
        String(20),
        nullable=False,
        default="NOT_REQUESTED",
        server_default="NOT_REQUESTED",
    )

    approved_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    notes = Column(
        String(2000),
        nullable=True,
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

    candidate = relationship("Candidate")
    job = relationship("Job")

    resume_version = relationship("ResumeVersion")

    status_history = relationship(
        "ApplicationStatusHistory",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="ApplicationStatusHistory.changed_at",
    )
