
import pymupdf
import pytest

import app.services.resume_selection_service as selection_service

from app.models.candidate import Candidate
from app.models.job import Job
from app.models.user import User


def register_and_login(
    client,
    email,
):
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

    return {
        "Authorization": f"Bearer {token}"
    }


def create_candidate_and_job(
    client,
    db_session,
    required_skills,
    email="resume-selection@example.com",
):
    headers = register_and_login(client, email)

    user = (
        db_session.query(User)
        .filter(User.email == email)
        .first()
    )
    assert user is not None

    candidate = Candidate(
        user_id=user.id,
        full_name="Resume Selection Test",
        email=email,
        education="B.Tech Computer Science",
        graduation_year=2027,
        cgpa="8.48",
        skills=["Python", "FastAPI", "Machine Learning"],
        experience_years=0,
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
    )

    db_session.add(candidate)
    db_session.flush()

    job = Job(
        company="Test Company",
        title="Software Engineer",
        location="Bangalore",
        description="Software engineering position.",
        job_url="https://example.com/resume-selection-test",
        source="test",
        source_job_id=f"resume-selection-{user.id}",
        required_skills=required_skills,
    )

    db_session.add(job)
    db_session.commit()

    return candidate, job, user.id, headers


def create_pdf(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)

    document = pymupdf.open()
    page = document.new_page()

    if text:
        page.insert_text((72, 72), text)

    document.save(str(path))
    document.close()

    return path


def save_resume_path(candidate, resume_type, path, root):
    relative_path = path.relative_to(root).as_posix()

    if resume_type == "backend":
        candidate.backend_resume_path = relative_path
    else:
        candidate.ai_resume_path = relative_path


def prepare_resume_storage(tmp_path, monkeypatch):
    storage_dir = tmp_path / "uploads" / "resumes"

    monkeypatch.setattr(
        selection_service,
        "BACKEND_ROOT",
        tmp_path,
    )

    monkeypatch.setattr(
        selection_service,
        "RESUME_STORAGE_DIR",
        storage_dir,
    )

    return storage_dir


def test_backend_resume_gets_higher_score(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python", "FastAPI", "PostgreSQL"],
    )

    backend_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf",
        "Python FastAPI PostgreSQL REST APIs Docker",
    )

    ai_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/ai.pdf",
        "Python",
    )

    save_resume_path(candidate, "backend", backend_pdf, tmp_path)
    save_resume_path(candidate, "ai", ai_pdf, tmp_path)
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["recommendation"] == "backend"
    assert result["selection_status"] == "RECOMMENDED"
    assert result["backend_resume"]["score"] == 100.0
    assert result["ai_resume"]["score"] == 33.33


def test_ai_resume_gets_higher_score(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python", "Machine Learning", "LangChain"],
    )

    backend_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf",
        "Python FastAPI PostgreSQL",
    )

    ai_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/ai.pdf",
        "Python Machine Learning LangChain",
    )

    save_resume_path(candidate, "backend", backend_pdf, tmp_path)
    save_resume_path(candidate, "ai", ai_pdf, tmp_path)
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["recommendation"] == "ai"
    assert result["selection_status"] == "RECOMMENDED"
    assert result["ai_resume"]["score"] == 100.0
    assert result["backend_resume"]["score"] == 33.33


def test_close_scores_require_manual_review(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    required_skills = [
        "Python", "FastAPI", "PostgreSQL", "Docker", "Git",
        "Machine Learning", "NLP", "LangChain", "Pandas", "NumPy",
    ]

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        required_skills,
    )

    backend_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf",
        "Python FastAPI PostgreSQL Docker Git "
        "Machine Learning NLP LangChain Pandas NumPy",
    )

    ai_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/ai.pdf",
        "Python FastAPI PostgreSQL Docker Git "
        "Machine Learning NLP LangChain Pandas",
    )

    save_resume_path(candidate, "backend", backend_pdf, tmp_path)
    save_resume_path(candidate, "ai", ai_pdf, tmp_path)
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["backend_resume"]["score"] == 100.0
    assert result["ai_resume"]["score"] == 90.0
    assert result["recommendation"] == "REVIEW_REQUIRED"
    assert result["selection_status"] == "REVIEW_REQUIRED"


def test_job_without_identifiable_skills_requires_review(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        [],
    )

    job.description = "Join our team and work on exciting projects."

    backend_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf",
        "Python FastAPI PostgreSQL",
    )

    ai_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/ai.pdf",
        "Machine Learning LangChain",
    )

    save_resume_path(candidate, "backend", backend_pdf, tmp_path)
    save_resume_path(candidate, "ai", ai_pdf, tmp_path)
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["required_skills"] == []
    assert result["recommendation"] == "REVIEW_REQUIRED"


def test_single_available_matching_resume_can_be_recommended(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python", "FastAPI"],
    )

    backend_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf",
        "Python FastAPI",
    )

    save_resume_path(candidate, "backend", backend_pdf, tmp_path)
    candidate.ai_resume_path = None
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["recommendation"] == "backend"
    assert result["backend_resume"]["score"] == 100.0
    assert result["ai_resume"]["available"] is False


def test_empty_pdf_requires_manual_review(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python", "FastAPI"],
    )

    backend_pdf = create_pdf(
        tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf",
        "",
    )

    save_resume_path(candidate, "backend", backend_pdf, tmp_path)
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["recommendation"] == "REVIEW_REQUIRED"
    assert result["backend_resume"]["available"] is False
    assert "no extractable text" in result["backend_resume"]["error"].lower()


def test_corrupted_pdf_requires_manual_review(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python", "FastAPI"],
    )

    corrupt_pdf = tmp_path / f"uploads/resumes/{candidate.id}/backend.pdf"
    corrupt_pdf.parent.mkdir(parents=True, exist_ok=True)
    corrupt_pdf.write_bytes(b"This is not a valid PDF document.")

    save_resume_path(candidate, "backend", corrupt_pdf, tmp_path)
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["recommendation"] == "REVIEW_REQUIRED"
    assert result["backend_resume"]["available"] is False
    assert result["backend_resume"]["error"] is not None


def test_both_missing_resumes_require_manual_review(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    prepare_resume_storage(tmp_path, monkeypatch)

    candidate, job, user_id, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python", "FastAPI"],
    )

    candidate.backend_resume_path = None
    candidate.ai_resume_path = None
    db_session.commit()

    result = selection_service.select_best_resume(
        db_session,
        candidate.id,
        job.id,
        user_id,
    )

    assert result["recommendation"] == "REVIEW_REQUIRED"
    assert result["backend_resume"]["available"] is False
    assert result["ai_resume"]["available"] is False


def test_resume_selection_requires_authentication(
    client,
    db_session,
):
    candidate, job, _, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python"],
        email="resume-auth-owner@example.com",
    )

    response = client.get(
        f"/api/v1/resume-selection/{candidate.id}/{job.id}"
    )

    assert response.status_code == 401


def test_user_cannot_select_resume_for_another_users_candidate(
    client,
    db_session,
):
    candidate, job, _, _ = create_candidate_and_job(
        client,
        db_session,
        ["Python"],
        email="resume-selection-owner@example.com",
    )

    other_headers = register_and_login(
        client,
        "resume-selection-other@example.com",
    )

    response = client.get(
        f"/api/v1/resume-selection/{candidate.id}/{job.id}",
        headers=other_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Candidate not found."


def test_owner_can_select_resume_for_own_candidate(
    client,
    db_session,
):
    candidate, job, _, owner_headers = create_candidate_and_job(
        client,
        db_session,
        ["Python"],
        email="resume-selection-valid-owner@example.com",
    )

    response = client.get(
        f"/api/v1/resume-selection/{candidate.id}/{job.id}",
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json()["candidate_id"] == candidate.id
    assert response.json()["job_id"] == job.id
    assert response.json()["recommendation"] == "REVIEW_REQUIRED"
