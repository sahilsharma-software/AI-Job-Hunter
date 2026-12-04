
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


QuestionCategory = Literal[
    "personal",
    "motivation",
    "technical",
    "project",
    "behavioral",
    "custom",
]

QuestionStatus = Literal[
    "DRAFT",
    "PENDING_REVIEW",
    "APPROVED",
    "REJECTED",
]


class ApplicationQuestionCreate(BaseModel):
    application_id: int = Field(gt=0)

    question_text: str = Field(
        min_length=3,
        max_length=5000,
    )

    category: QuestionCategory = "custom"

    @field_validator("question_text")
    @classmethod
    def validate_question_text(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 3:
            raise ValueError(
                "Question must contain at least 3 non-whitespace characters"
            )

        return value


class ApplicationQuestionAnswerUpdate(BaseModel):
    reviewed_answer: str = Field(
        min_length=1,
        max_length=10000,
    )

    @field_validator("reviewed_answer")
    @classmethod
    def validate_reviewed_answer(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Answer cannot be empty")

        return value


class ApplicationQuestionReview(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]

    reviewed_answer: str | None = Field(
        default=None,
        max_length=10000,
    )

    review_notes: str | None = Field(
        default=None,
        max_length=2000,
    )

    @field_validator("reviewed_answer")
    @classmethod
    def validate_optional_answer(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("Reviewed answer cannot be empty")

        return value

    @field_validator("review_notes")
    @classmethod
    def normalize_review_notes(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        value = value.strip()

        return value or None


class ApplicationQuestionResponse(BaseModel):
    id: int
    application_id: int
    question_text: str
    category: str

    generated_answer: str | None
    reviewed_answer: str | None

    missing_information: str | None
    confidence: str | None

    status: QuestionStatus
    review_notes: str | None

    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
