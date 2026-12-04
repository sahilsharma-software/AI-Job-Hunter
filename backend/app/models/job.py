
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Boolean,
    JSON,
    UniqueConstraint,
    func,
    text,
)

from app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    __table_args__ = (
        UniqueConstraint(
            "source",
            "source_job_id",
            name="uq_job_source_external_id"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    company = Column(String(200), nullable=False, index=True)
    title = Column(String(300), nullable=False, index=True)
    location = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)

    job_url = Column(String(1000), nullable=False, unique=True)
    source = Column(String(100), nullable=False)
    source_job_id = Column(String(300), nullable=True)

    min_experience = Column(Integer, nullable=True)
    max_experience = Column(Integer, nullable=True)

    employment_type = Column(String(100), nullable=True)
    is_remote = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    # New field: skills specifically required by this job
    required_skills = Column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'::json")
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
