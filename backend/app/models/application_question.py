
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func,
)

from app.core.database import Base


class ApplicationQuestion(Base):
    __tablename__ = "application_questions"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    application_id = Column(
        Integer,
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    question_text = Column(
        Text,
        nullable=False,
    )

    category = Column(
        String(30),
        nullable=False,
        default="custom",
        server_default="custom",
    )

    generated_answer = Column(
        Text,
        nullable=True,
    )

    reviewed_answer = Column(
        Text,
        nullable=True,
    )

    missing_information = Column(
        Text,
        nullable=True,
    )

    confidence = Column(
        String(20),
        nullable=True,
    )

    status = Column(
        String(30),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
        index=True,
    )

    review_notes = Column(
        Text,
        nullable=True,
    )

    reviewed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
