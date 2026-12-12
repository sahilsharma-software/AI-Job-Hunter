import pymupdf
import app.services.application_service as application_service
import app.services.resume_selection_service as selection_service
from app.models.candidate import Candidate
from app.models.job import Job
from app.models.resume import Resume, ResumeVersion
from app.models.user import User
from app.models.application import Application
from app.models.application_history import ApplicationStatusHistory
from uuid import uuid4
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
    unique_id = uuid4().hex

    job = Job(
        company="Integration Test Company",
        title="Software Engineer",
        location="Bangalore",
        description="Python and AI engineering role.",
        job_url=f"https://example.com/integration-test-job-{unique_id}",
        source="manual",
        source_job_id=f"integration-test-job-{unique_id}",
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
def create_library_resume(
    db_session,
    candidate,
    name="Custom Backend Resume",
    category="backend",
    is_archived=False,
):
    resume = Resume(
        candidate_id=candidate.id,
        name=name,
        category=category,
        is_archived=is_archived,
    )
    db_session.add(resume)
    db_session.flush()
    version = ResumeVersion(
        resume_id=resume.id,
        version_number=1,
        file_path=f"uploads/resumes/{candidate.id}/library_test.pdf",
        original_filename="library_test.pdf",
        file_size=1024,
        mime_type="application/pdf",
        sha256="a" * 64,
        is_current=True,
    )
    db_session.add(version)
    db_session.commit()
    db_session.refresh(resume)
    db_session.refresh(version)
    return resume, version
def create_application_request(
    client,
    candidate,
    job,
    resume_type=None,
    resume_version_id=None,
):
    return client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
            "resume_type": resume_type,
            "resume_version_id": resume_version_id,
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
    assert response.json()["resume_version_id"] is None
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
    assert response.json()["resume_version_id"] is None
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
    assert response.json()["resume_version_id"] is None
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
    assert response.json()["resume_version_id"] is None
def test_application_saves_explicit_library_resume_version(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python", "FastAPI"])
    _, version = create_library_resume(
        db_session,
        candidate,
        category="backend",
    )
    response = create_application_request(
        client,
        candidate,
        job,
        resume_version_id=version.id,
    )
    assert response.status_code == 201
    assert response.json()["resume_version_id"] == version.id
    assert response.json()["resume_type"] == "backend"
def test_application_saves_automatically_recommended_library_version(
    client,
    db_session,
    monkeypatch,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python", "FastAPI"])
    _, version = create_library_resume(
        db_session,
        candidate,
        name="Python Backend Resume",
        category="backend",
    )
    def fake_selection(**kwargs):
        return {
            "recommendation": "resume:1",
            "recommended_resume_id": 1,
            "recommended_version_id": version.id,
        }
    monkeypatch.setattr(
        application_service,
        "select_best_resume",
        fake_selection,
    )
    response = create_application_request(
        client,
        candidate,
        job,
    )
    assert response.status_code == 201
    assert response.json()["resume_version_id"] == version.id
    assert response.json()["resume_type"] == "backend"
def test_archived_library_resume_version_is_rejected(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])
    _, version = create_library_resume(
        db_session,
        candidate,
        is_archived=True,
    )
    response = create_application_request(
        client,
        candidate,
        job,
        resume_version_id=version.id,
    )
    assert response.status_code == 422
def test_other_candidates_resume_version_is_rejected(
    client,
    db_session,
):
    user_id = register_and_login(client)

    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])

    # Register a separate account for the foreign candidate.
    foreign_email = "foreign-resume-owner@example.com"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": foreign_email,
            "password": "StrongPassword123!",
        },
    )
    assert register_response.status_code == 201

    foreign_user = (
        db_session.query(User)
        .filter(User.email == foreign_email)
        .one()
    )

    another_candidate = create_test_candidate(
        db_session,
        foreign_user.id,
    )

    _, foreign_version = create_library_resume(
        db_session,
        another_candidate,
    )

    # Original user's token is still active.
    response = create_application_request(
        client,
        candidate,
        job,
        resume_version_id=foreign_version.id,
    )

    assert response.status_code == 422

def test_application_rejects_both_legacy_and_library_selection(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])
    _, version = create_library_resume(
        db_session,
        candidate,
    )
    response = create_application_request(
        client,
        candidate,
        job,
        resume_type="backend",
        resume_version_id=version.id,
    )
    assert response.status_code == 422
def change_application_resume(client, application_id, version_id):
    return client.patch(
        f"/api/v1/applications/{application_id}/resume",
        json={"resume_version_id": version_id},
    )


def create_application_with_resume(
    client,
    db_session,
    candidate,
    job,
    version,
):
    response = create_application_request(
        client,
        candidate,
        job,
        resume_version_id=version.id,
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_saved_application_resume_can_be_changed(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])

    _, first_version = create_library_resume(
        db_session,
        candidate,
        name="First Resume",
    )

    _, second_version = create_library_resume(
        db_session,
        candidate,
        name="Second Resume",
        category="ai",
    )

    application_id = create_application_with_resume(
        client,
        db_session,
        candidate,
        job,
        first_version,
    )

    response = change_application_resume(
        client,
        application_id,
        second_version.id,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["resume_version_id"] == second_version.id
    assert data["resume_type"] == "ai"
    assert data["status"] == "SAVED"
    assert data["approval_status"] == "NOT_REQUESTED"
    assert data["approved_at"] is None


def test_pending_application_resume_change_resets_approval(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])

    _, first_version = create_library_resume(
        db_session,
        candidate,
        name="First Resume",
    )

    _, second_version = create_library_resume(
        db_session,
        candidate,
        name="Updated Resume",
    )

    application_id = create_application_with_resume(
        client,
        db_session,
        candidate,
        job,
        first_version,
    )

    application = db_session.query(Application).filter_by(
        id=application_id
    ).one()

    application.status = "PENDING_APPROVAL"
    application.approval_status = "PENDING"
    db_session.commit()

    response = change_application_resume(
        client,
        application_id,
        second_version.id,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["resume_version_id"] == second_version.id
    assert data["status"] == "SAVED"
    assert data["approval_status"] == "NOT_REQUESTED"
    assert data["approved_at"] is None

    history = (
        db_session.query(ApplicationStatusHistory)
        .filter_by(application_id=application_id)
        .order_by(ApplicationStatusHistory.id.desc())
        .first()
    )

    assert history is not None
    assert history.old_status == "PENDING_APPROVAL"
    assert history.new_status == "SAVED"
    assert str(first_version.id) in history.remarks
    assert str(second_version.id) in history.remarks


def test_archived_resume_cannot_be_assigned_to_application(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])

    _, first_version = create_library_resume(
        db_session,
        candidate,
    )

    _, archived_version = create_library_resume(
        db_session,
        candidate,
        name="Archived Resume",
        is_archived=True,
    )

    application_id = create_application_with_resume(
        client,
        db_session,
        candidate,
        job,
        first_version,
    )

    response = change_application_resume(
        client,
        application_id,
        archived_version.id,
    )

    assert response.status_code == 422

    application = db_session.query(Application).filter_by(
        id=application_id
    ).one()

    assert application.resume_version_id == first_version.id
    assert application.status == "SAVED"


def test_foreign_candidate_resume_cannot_be_assigned(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])

    _, own_version = create_library_resume(
        db_session,
        candidate,
    )

    application_id = create_application_with_resume(
        client,
        db_session,
        candidate,
        job,
        own_version,
    )

    foreign_email = "foreign-change-resume@example.com"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": foreign_email,
            "password": "StrongPassword123!",
        },
    )

    assert register_response.status_code == 201

    foreign_user = (
        db_session.query(User)
        .filter(User.email == foreign_email)
        .one()
    )

    foreign_candidate = create_test_candidate(
        db_session,
        foreign_user.id,
    )

    _, foreign_version = create_library_resume(
        db_session,
        foreign_candidate,
    )

    response = change_application_resume(
        client,
        application_id,
        foreign_version.id,
    )

    assert response.status_code == 422

    application = db_session.query(Application).filter_by(
        id=application_id
    ).one()

    assert application.resume_version_id == own_version.id

def test_approved_and_applied_applications_reject_resume_changes(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)

    _, first_version = create_library_resume(
        db_session,
        candidate,
    )

    _, second_version = create_library_resume(
        db_session,
        candidate,
        name="Second Resume",
    )

    for index, application_status in enumerate(
        ["APPROVED", "APPLIED"],
        start=1,
    ):
        job = create_test_job(
            db_session,
            ["Python"],
        )

        application_id = create_application_with_resume(
            client,
            db_session,
            candidate,
            job,
            first_version,
        )

        application = db_session.query(Application).filter_by(
            id=application_id
        ).one()

        application.status = application_status
        application.approval_status = "APPROVED"
        db_session.commit()

        response = change_application_resume(
            client,
            application_id,
            second_version.id,
        )

        assert response.status_code == 409

        db_session.refresh(application)

        assert application.resume_version_id == first_version.id
        assert application.status == application_status

def test_application_resume_change_records_history(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_test_candidate(db_session, user_id)
    job = create_test_job(db_session, ["Python"])

    _, first_version = create_library_resume(
        db_session,
        candidate,
        name="Original Resume",
    )

    _, second_version = create_library_resume(
        db_session,
        candidate,
        name="Replacement Resume",
    )

    application_id = create_application_with_resume(
        client,
        db_session,
        candidate,
        job,
        first_version,
    )

    response = change_application_resume(
        client,
        application_id,
        second_version.id,
    )

    assert response.status_code == 200

    history = (
        db_session.query(ApplicationStatusHistory)
        .filter_by(application_id=application_id)
        .order_by(ApplicationStatusHistory.id.desc())
        .first()
    )

    assert history is not None
    assert history.old_status == "SAVED"
    assert history.new_status == "SAVED"
    assert str(first_version.id) in history.remarks
    assert str(second_version.id) in history.remarks


def test_another_user_cannot_change_application_resume(
    client,
    db_session,
):
    owner_id = register_and_login(client)

    candidate = create_test_candidate(db_session, owner_id)
    job = create_test_job(db_session, ["Python"])

    _, first_version = create_library_resume(
        db_session,
        candidate,
    )

    _, second_version = create_library_resume(
        db_session,
        candidate,
        name="Second Resume",
    )

    application_id = create_application_with_resume(
        client,
        db_session,
        candidate,
        job,
        first_version,
    )

    foreign_email = "unauthorized-resume-user@example.com"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": foreign_email,
            "password": "StrongPassword123!",
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        data={
            "username": foreign_email,
            "password": "StrongPassword123!",
        },
    )
    assert login_response.status_code == 200

    client.headers.update({
        "Authorization": (
            f"Bearer {login_response.json()['access_token']}"
        )
    })

    response = change_application_resume(
        client,
        application_id,
        second_version.id,
    )

    assert response.status_code == 404

    db_session.expire_all()

    application = db_session.query(Application).filter_by(
        id=application_id
    ).one()

    assert application.resume_version_id == first_version.id
    assert application.status == "SAVED"