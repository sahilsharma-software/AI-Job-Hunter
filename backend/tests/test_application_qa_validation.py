
import pytest
from pydantic import ValidationError

from app.schemas.application_qa import (
    ApplicationQuestionCreate,
    ApplicationQuestionAnswerUpdate,
    ApplicationQuestionReview,
)


def test_question_rejects_whitespace_only_text():
    with pytest.raises(ValidationError):
        ApplicationQuestionCreate(
            application_id=1,
            question_text="   ",
            category="personal",
        )


def test_question_trims_surrounding_whitespace():
    question = ApplicationQuestionCreate(
        application_id=1,
        question_text="  Tell me about yourself.  ",
        category="personal",
    )

    assert question.question_text == "Tell me about yourself."


def test_answer_rejects_whitespace_only_text():
    with pytest.raises(ValidationError):
        ApplicationQuestionAnswerUpdate(
            reviewed_answer="   ",
        )


def test_answer_trims_surrounding_whitespace():
    answer = ApplicationQuestionAnswerUpdate(
        reviewed_answer="  My final answer.  ",
    )

    assert answer.reviewed_answer == "My final answer."


def test_review_rejects_whitespace_only_answer():
    with pytest.raises(ValidationError):
        ApplicationQuestionReview(
            decision="APPROVED",
            reviewed_answer="   ",
        )


def test_review_normalizes_empty_notes():
    review = ApplicationQuestionReview(
        decision="REJECTED",
        review_notes="   ",
    )

    assert review.review_notes is None
