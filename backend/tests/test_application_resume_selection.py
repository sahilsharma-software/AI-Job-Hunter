
import pymupdf

import app.services.application_service as application_service
import app.services.resume_selection_service as selection_service

from app.models.candidate import Candidate
from app.models.job import Job


def register_and_login(client):
    email = "resume-selection@example.com"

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


def create_test_candidate(db_session, user_id):
    candidate = Candidate(
        user_id=user_id,
        full_name="Resume Integration Candidate",
        education="B.Tech CSE",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        experience_years=0,
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    return candidate


def create_test_job(db_session, required_skills):
    job = Job(
        company="Integration Test Company",
        title="Software Engineer",
        location="Bangalore",
        description="Python and AI engineering role.",
        job_url="https://example.com/integration-test-job",
        source="manual",
        source_job_id="integration-test-job",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=required_skills,
    )

    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    return job


def create_pdf(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)

    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    document.save(str(path))
    document.close()

    return path


def configure_resume_storage(tmp_path, monkeypatch):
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


def attach_resumes(candidate, tmp_path, backend_text, ai_text):
    candidate_dir = (
        tmp_path / "uploads" / "resumes" / str(candidate.id)
    )

    if backend_text is not None:
        backend_path = create_pdf(
            candidate_dir / "backend.pdf",
            backend_text,
        )
        candidate.backend_resume_path = (
            backend_path.relative_to(tmp_path).as_posix()
        )

    if ai_text is not None:
        ai_path = create_pdf(
            candidate_dir / "ai.pdf",
            ai_text,
        )
        candidate.ai_resume_path = (
            ai_path.relative_to(tmp_path).as_posix()
        )


def create_application_request(
    client,
    candidate,
    job,
    resume_type=None,
):
    return client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
            "resume_type": resume_type,
        },
    )


def test_application_automatically_selects_backend_resume(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    configure_resume_storage(tmp_path, monkeypatch)

    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(
        db_session,
        ["Python", "FastAPI", "PostgreSQL"],
    )

    attach_resumes(
        candidate,
        tmp_path,
        backend_text="Python FastAPI PostgreSQL Docker",
        ai_text="Python",
    )

    db_session.commit()

    response = create_application_request(
        client,
        candidate,
        job,
    )

    assert response.status_code == 201
    assert response.json()["resume_type"] == "backend"


def test_application_automatically_selects_ai_resume(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    configure_resume_storage(tmp_path, monkeypatch)

    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(
        db_session,
        ["Python", "Machine Learning", "LangChain"],
    )

    attach_resumes(
        candidate,
        tmp_path,
        backend_text="Python FastAPI PostgreSQL",
        ai_text="Python Machine Learning LangChain",
    )

    db_session.commit()

    response = create_application_request(
        client,
        candidate,
        job,
    )

    assert response.status_code == 201
    assert response.json()["resume_type"] == "ai"


def test_application_keeps_resume_empty_when_manual_review_required(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    configure_resume_storage(tmp_path, monkeypatch)

    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(
        db_session,
        ["Python", "FastAPI"],
    )

    candidate.backend_resume_path = None
    candidate.ai_resume_path = None

    db_session.commit()

    response = create_application_request(
        client,
        candidate,
        job,
    )

    assert response.status_code == 201
    assert response.json()["resume_type"] is None


def test_explicit_resume_choice_overrides_automatic_selection(
    client,
    db_session,
    tmp_path,
    monkeypatch,
):
    configure_resume_storage(tmp_path, monkeypatch)

    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(
        db_session,
        ["Python", "FastAPI", "PostgreSQL"],
    )

    attach_resumes(
        candidate,
        tmp_path,
        backend_text="Python FastAPI PostgreSQL",
        ai_text="Python",
    )

    db_session.commit()

    def unexpected_automatic_selection(*args, **kwargs):
        raise AssertionError(
            "Automatic selection should not run for explicit choices."
        )

    monkeypatch.setattr(
        application_service,
        "select_best_resume",
        unexpected_automatic_selection,
    )

    response = create_application_request(
        client,
        candidate,
        job,
        resume_type="ai",
    )

    assert response.status_code == 201
    assert response.json()["resume_type"] == "ai"
