
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.integrations.llm.gemini_client import (
    GeminiConfigurationError,
    GeminiGenerationError,
)
from app.models.user import User
from app.schemas.application_qa import (
    ApplicationQuestionCreate,
    ApplicationQuestionAnswerUpdate,
    ApplicationQuestionReview,
    ApplicationQuestionResponse,
)
from app.services.application_qa_service import (
    create_application_question,
    get_application_questions,
    generate_question_answer,
    update_application_question_answer,
    review_application_question,
)


router = APIRouter(
    prefix="/application-qa",
    tags=["Application Q&A"],
)


def handle_qa_error(error: ValueError):
    message = str(error)

    if message in {
        "Application not found",
        "Application question not found",
        "Candidate not found",
        "Job not found",
    }:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=message,
        )

    if message in {
        "Approved answers cannot be regenerated",
        "Approved answers cannot be edited",
        "Generate an answer before editing it",
        "Only pending answers can be reviewed",
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        )

    if message in {
        "Resume selection is required before generating answers",
        "Selected resume is missing or unavailable",
        "An answer is required before approval",
    }:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=message,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=message,
    )


def handle_gemini_error(error: Exception):
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=str(error),
    )


@router.post(
    "",
    response_model=ApplicationQuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question_endpoint(
    question_data: ApplicationQuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_application_question(
            db,
            question_data,
            current_user.id,
        )
    except ValueError as error:
        handle_qa_error(error)


@router.get(
    "/application/{application_id}",
    response_model=list[ApplicationQuestionResponse],
)
def get_application_questions_endpoint(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_application_questions(
            db,
            application_id,
            current_user.id,
        )
    except ValueError as error:
        handle_qa_error(error)


@router.post(
    "/{question_id}/generate",
    response_model=ApplicationQuestionResponse,
)
def generate_answer_endpoint(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return generate_question_answer(
            db,
            question_id,
            current_user.id,
        )
    except ValueError as error:
        handle_qa_error(error)
    except (
        GeminiConfigurationError,
        GeminiGenerationError,
    ) as error:
        handle_gemini_error(error)


@router.patch(
    "/{question_id}/answer",
    response_model=ApplicationQuestionResponse,
)
def update_answer_endpoint(
    question_id: int,
    update_data: ApplicationQuestionAnswerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return update_application_question_answer(
            db,
            question_id,
            update_data,
            current_user.id,
        )
    except ValueError as error:
        handle_qa_error(error)


@router.post(
    "/{question_id}/review",
    response_model=ApplicationQuestionResponse,
)
def review_answer_endpoint(
    question_id: int,
    review_data: ApplicationQuestionReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return review_application_question(
            db,
            question_id,
            review_data,
            current_user.id,
        )
    except ValueError as error:
        handle_qa_error(error)
