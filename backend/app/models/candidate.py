from sqlalchemy import (
    Column,
    Integer,
    String,
    JSON,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Candidate(Base):
    __tablename__ = "candidates"

    __table_args__ = (
        UniqueConstraint("user_id", name="uq_candidates_user_id"),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    full_name = Column(String(200), nullable=False)

    email = Column(String(255), nullable=True, unique=True)

    phone = Column(String(30), nullable=True)

    education = Column(String(300), nullable=False)

    university = Column(String(300), nullable=True)

    graduation_year = Column(Integer, nullable=False)

    cgpa = Column(String(20), nullable=True)

    skills = Column(JSON, nullable=False, default=list)

    experience_years = Column(Integer, nullable=False, default=0)

    preferred_roles = Column(JSON, nullable=False, default=list)

    preferred_locations = Column(JSON, nullable=False, default=list)

    backend_resume_path = Column(String(1000), nullable=True)

    ai_resume_path = Column(String(1000), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user = relationship(
        "User",
        back_populates="candidate",
    )