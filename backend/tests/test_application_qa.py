
import app.services.application_qa_service as qa_service

from app.models.application import Application
from app.models.application_question import ApplicationQuestion
from app.models.candidate import Candidate
from app.models.job import Job


def register_and_login(client, email="qa-owner@example.com"):
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": "StrongPassword123!",
        },
    )
    assert login_response.status_code == 200

    token = login_response.json()["access_token"]
    client.headers.update(
        {"Authorization": f"Bearer {token}"}
    )

    me_response = client.get("/api/v1/auth/me")
    assert me_response.status_code == 200

    return me_response.json()["id"]


def create_test_application(
    db_session,
    user_id,
    resume_type="backend",
):
    candidate = Candidate(
        user_id=user_id,
        full_name="QA Test Candidate",
        education="B.Tech CSE",
        university="Test University",
        graduation_year=2027,
        cgpa="8.48",
        skills=["Python", "FastAPI", "PostgreSQL"],
        experience_years=0,
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        backend_resume_path="uploads/resumes/1/backend.pdf",
        ai_resume_path="uploads/resumes/1/ai.pdf",
    )

    job = Job(
        company="QA Test Company",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python FastAPI PostgreSQL backend role.",
        job_url="https://example.com/qa-test-job",
        source="manual",
        source_job_id="qa-test-job",
        min_experience=0,
        max_experience=2,
        employment_type="Full-time",
        is_remote=False,
        is_active=True,
        required_skills=["Python", "FastAPI", "PostgreSQL"],
    )

    db_session.add_all([candidate, job])
    db_session.commit()

    db_session.refresh(candidate)
    db_session.refresh(job)

    application = Application(
        candidate_id=candidate.id,
        job_id=job.id,
        status="SAVED",
        approval_status="NOT_REQUESTED",
        resume_type=resume_type,
    )

    db_session.add(application)
    db_session.commit()
    db_session.refresh(application)

    return candidate, job, application


def create_question(client, application_id):
    return client.post(
        "/api/v1/application-qa",
        json={
            "application_id": application_id,
            "question_text": "Tell me about yourself.",
            "category": "personal",
        },
    )


def configure_resume_mock(monkeypatch):
    monkeypatch.setattr(
        qa_service,
        "_resolve_resume_path",
        lambda path: "mocked-resume.pdf",
    )

    monkeypatch.setattr(
        qa_service,
        "_extract_pdf_text",
        lambda path: (
            "B.Tech CSE candidate. "
            "Python, FastAPI and PostgreSQL skills. "
            "Academic backend projects."
        ),
    )


def test_create_and_list_application_questions(
    client,
    db_session,
):
    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    create_response = create_question(
        client,
        application.id,
    )

    assert create_response.status_code == 201

    created = create_response.json()

    assert created["application_id"] == application.id
    assert created["question_text"] == "Tell me about yourself."
    assert created["category"] == "personal"
    assert created["status"] == "DRAFT"

    list_response = client.get(
        f"/api/v1/application-qa/application/{application.id}"
    )

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["id"] == created["id"]


def test_create_question_for_missing_application_returns_404(
    client,
):
    register_and_login(client)

    response = client.post(
        "/api/v1/application-qa",
        json={
            "application_id": 999999,
            "question_text": "Tell me about yourself.",
            "category": "personal",
        },
    )

    assert response.status_code == 404


def test_list_questions_for_missing_application_returns_404(
    client,
):
    register_and_login(client)

    response = client.get(
        "/api/v1/application-qa/application/999999"
    )

    assert response.status_code == 404


def test_generate_answer_successfully(
    client,
    db_session,
    monkeypatch,
):
    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    assert question_response.status_code == 201

    question_id = question_response.json()["id"]

    def mock_generate_text(prompt):
        assert "STRICT FACTUAL RULES" in prompt
        assert "Python" in prompt
        return (
            "DRAFT ANSWER:\n"
            "I am a B.Tech CSE graduate with knowledge of "
            "Python, FastAPI and PostgreSQL. I have worked "
            "on academic backend projects.\n\n"
            "MISSING INFORMATION:\n"
            "Specific project details should be added.\n\n"
            "CONFIDENCE:\n"
            "High"
        )

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        mock_generate_text,
    )

    response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "PENDING_REVIEW"
    assert "B.Tech CSE graduate" in data["generated_answer"]
    assert data["missing_information"] == (
        "Specific project details should be added."
    )
    assert data["confidence"] == "High"
    assert data["reviewed_answer"] is None


def test_generation_requires_selected_resume(
    client,
    db_session,
):
    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
        resume_type=None,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert response.status_code == 422
    assert "Resume selection is required" in response.json()["detail"]


def test_generation_handles_missing_resume(
    client,
    db_session,
    monkeypatch,
):
    register_and_login(client)

    monkeypatch.setattr(
        qa_service,
        "_resolve_resume_path",
        lambda path: None,
    )

    user_id = client.get("/api/v1/auth/me").json()["id"]
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert response.status_code == 422
    assert "Selected resume is missing" in response.json()["detail"]


def test_generation_handles_gemini_failure(
    client,
    db_session,
    monkeypatch,
):
    from app.integrations.llm.gemini_client import GeminiGenerationError

    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    def failing_generate_text(prompt):
        raise GeminiGenerationError("Gemini generation failed")

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        failing_generate_text,
    )

    response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert response.status_code == 503


def test_edit_generated_answer(
    client,
    db_session,
    monkeypatch,
):
    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        lambda prompt: (
            "DRAFT ANSWER:\nOriginal answer\n\n"
            "MISSING INFORMATION:\nNone\n\n"
            "CONFIDENCE:\nMedium"
        ),
    )

    generate_response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert generate_response.status_code == 200

    edit_response = client.patch(
        f"/api/v1/application-qa/{question_id}/answer",
        json={
            "reviewed_answer": "My improved and reviewed answer."
        },
    )

    assert edit_response.status_code == 200

    data = edit_response.json()

    assert data["reviewed_answer"] == "My improved and reviewed answer."
    assert data["status"] == "PENDING_REVIEW"


def test_cannot_edit_before_generation(
    client,
    db_session,
):
    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    response = client.patch(
        f"/api/v1/application-qa/{question_id}/answer",
        json={
            "reviewed_answer": "Edited answer."
        },
    )

    assert response.status_code == 409


def test_approve_generated_answer(
    client,
    db_session,
    monkeypatch,
):
    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        lambda prompt: (
            "DRAFT ANSWER:\nGenerated answer\n\n"
            "MISSING INFORMATION:\nNone\n\n"
            "CONFIDENCE:\nHigh"
        ),
    )

    generate_response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert generate_response.status_code == 200

    review_response = client.post(
        f"/api/v1/application-qa/{question_id}/review",
        json={
            "decision": "APPROVED",
            "reviewed_answer": "Final human-approved answer.",
            "review_notes": "Reviewed and verified.",
        },
    )

    assert review_response.status_code == 200

    data = review_response.json()

    assert data["status"] == "APPROVED"
    assert data["reviewed_answer"] == "Final human-approved answer."
    assert data["review_notes"] == "Reviewed and verified."
    assert data["reviewed_at"] is not None


def test_reject_generated_answer(
    client,
    db_session,
    monkeypatch,
):
    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        lambda prompt: (
            "DRAFT ANSWER:\nGenerated answer\n\n"
            "MISSING INFORMATION:\nNone\n\n"
            "CONFIDENCE:\nMedium"
        ),
    )

    generate_response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )
    assert generate_response.status_code == 200

    response = client.post(
        f"/api/v1/application-qa/{question_id}/review",
        json={
            "decision": "REJECTED",
            "review_notes": "The answer needs improvement.",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "REJECTED"
    assert data["review_notes"] == "The answer needs improvement."


def test_approved_answer_cannot_be_edited_or_regenerated(
    client,
    db_session,
    monkeypatch,
):
    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        lambda prompt: (
            "DRAFT ANSWER:\nGenerated answer\n\n"
            "MISSING INFORMATION:\nNone\n\n"
            "CONFIDENCE:\nHigh"
        ),
    )

    generate_response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )
    assert generate_response.status_code == 200

    approval_response = client.post(
        f"/api/v1/application-qa/{question_id}/review",
        json={
            "decision": "APPROVED",
        },
    )
    assert approval_response.status_code == 200

    edit_response = client.patch(
        f"/api/v1/application-qa/{question_id}/answer",
        json={
            "reviewed_answer": "Trying to overwrite approved answer."
        },
    )

    generate_again_response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )

    assert edit_response.status_code == 409
    assert generate_again_response.status_code == 409


def test_rejected_answer_cannot_be_approved_without_regeneration(
    client,
    db_session,
    monkeypatch,
):
    configure_resume_mock(monkeypatch)

    user_id = register_and_login(client)
    _, _, application = create_test_application(
        db_session,
        user_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    monkeypatch.setattr(
        qa_service,
        "generate_text",
        lambda prompt: (
            "DRAFT ANSWER:\nGenerated answer\n\n"
            "MISSING INFORMATION:\nNone\n\n"
            "CONFIDENCE:\nMedium"
        ),
    )

    generate_response = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )
    assert generate_response.status_code == 200

    reject_response = client.post(
        f"/api/v1/application-qa/{question_id}/review",
        json={
            "decision": "REJECTED",
        },
    )

    assert reject_response.status_code == 200
    assert reject_response.json()["status"] == "REJECTED"

    approve_response = client.post(
        f"/api/v1/application-qa/{question_id}/review",
        json={
            "decision": "APPROVED",
        },
    )

    assert approve_response.status_code == 409


def test_application_qa_requires_authentication(client):
    responses = [
        client.post(
            "/api/v1/application-qa",
            json={
                "application_id": 1,
                "question_text": "Tell me about yourself.",
                "category": "personal",
            },
        ),
        client.get(
            "/api/v1/application-qa/application/1"
        ),
        client.post(
            "/api/v1/application-qa/1/generate"
        ),
        client.patch(
            "/api/v1/application-qa/1/answer",
            json={"reviewed_answer": "Unauthorized edit"},
        ),
        client.post(
            "/api/v1/application-qa/1/review",
            json={"decision": "APPROVED"},
        ),
    ]

    assert all(response.status_code == 401 for response in responses)


def test_another_user_cannot_create_or_read_application_questions(
    client,
    db_session,
):
    owner_id = register_and_login(
        client,
        "qa-first-owner@example.com",
    )
    _, _, application = create_test_application(
        db_session,
        owner_id,
    )

    owner_question = create_question(
        client,
        application.id,
    )
    assert owner_question.status_code == 201

    question_id = owner_question.json()["id"]

    register_and_login(
        client,
        "qa-second-owner@example.com",
    )

    foreign_create = create_question(
        client,
        application.id,
    )
    foreign_list = client.get(
        f"/api/v1/application-qa/application/{application.id}"
    )
    foreign_generate = client.post(
        f"/api/v1/application-qa/{question_id}/generate"
    )
    foreign_edit = client.patch(
        f"/api/v1/application-qa/{question_id}/answer",
        json={"reviewed_answer": "Unauthorized edit"},
    )
    foreign_review = client.post(
        f"/api/v1/application-qa/{question_id}/review",
        json={"decision": "APPROVED"},
    )

    assert foreign_create.status_code == 404
    assert foreign_list.status_code == 404
    assert foreign_generate.status_code == 404
    assert foreign_edit.status_code == 404
    assert foreign_review.status_code == 404

    db_session.expire_all()

    stored_question = (
        db_session.query(ApplicationQuestion)
        .filter(ApplicationQuestion.id == question_id)
        .first()
    )

    assert stored_question.status == "DRAFT"
    assert stored_question.generated_answer is None
    assert stored_question.reviewed_answer is None


def test_another_user_cannot_access_question_from_foreign_application(
    client,
    db_session,
):
    owner_id = register_and_login(
        client,
        "qa-question-owner@example.com",
    )
    _, _, application = create_test_application(
        db_session,
        owner_id,
    )

    question_response = create_question(
        client,
        application.id,
    )
    question_id = question_response.json()["id"]

    register_and_login(
        client,
        "qa-question-outsider@example.com",
    )

    response = client.get(
        f"/api/v1/application-qa/application/{application.id}"
    )

    assert response.status_code == 404

    # Verify that no foreign question information is returned.
    assert response.json()["detail"] == "Application not found"
