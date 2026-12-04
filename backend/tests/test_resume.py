from pathlib import Path

import pytest

import app.services.resume_service as resume_service
from app.models.candidate import Candidate


@pytest.fixture
def resume_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(
        resume_service,
        "BACKEND_ROOT",
        tmp_path,
    )

    storage_dir = tmp_path / "uploads" / "resumes"

    monkeypatch.setattr(
        resume_service,
        "RESUME_STORAGE_DIR",
        storage_dir,
    )

    return tmp_path, storage_dir


def register_and_login(
    client,
    email="resume-test@example.com",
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


def create_test_candidate(
    client,
    email="resume-test@example.com",
):
    headers = register_and_login(client, email)

    payload = {
        "full_name": "Resume Test Candidate",
        "email": email,
        "education": "B.Tech Computer Science",
        "graduation_year": 2027,
        "cgpa": "8.48",
        "skills": ["Python", "FastAPI"],
        "experience_years": 0,
        "preferred_roles": ["Python Backend Developer"],
        "preferred_locations": ["Bangalore"],
    }

    response = client.post(
        "/api/v1/candidates/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201

    return response.json()["id"], headers


def test_upload_backend_resume(client, db_session, resume_storage):
    root, storage_dir = resume_storage
    candidate_id, headers = create_test_candidate(client)

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/backend",
        files={
            "file": (
                "backend_resume.pdf",
                b"%PDF-1.4\nTest PDF content",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["resume_type"] == "backend"

    db_session.expire_all()

    candidate = (
        db_session.query(Candidate)
        .filter(Candidate.id == candidate_id)
        .first()
    )

    assert candidate.backend_resume_path is not None

    saved_file = root / candidate.backend_resume_path

    assert saved_file.exists()
    assert saved_file.read_bytes().startswith(b"%PDF-")
    assert saved_file.parent == storage_dir / str(candidate_id)


def test_upload_ai_resume(client, db_session, resume_storage):
    root, _ = resume_storage
    candidate_id, headers = create_test_candidate(client)

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/ai",
        files={
            "file": (
                "ai_resume.pdf",
                b"%PDF-1.4\nAI resume content",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["resume_type"] == "ai"

    db_session.expire_all()

    candidate = (
        db_session.query(Candidate)
        .filter(Candidate.id == candidate_id)
        .first()
    )

    assert candidate.ai_resume_path is not None
    assert (root / candidate.ai_resume_path).exists()


def test_replacing_resume_removes_old_managed_file(
    client,
    db_session,
    resume_storage,
):
    root, _ = resume_storage
    candidate_id, headers = create_test_candidate(client)

    url = f"/api/v1/resumes/{candidate_id}/backend"

    first_response = client.post(
        url,
        files={
            "file": (
                "first.pdf",
                b"%PDF-1.4\nFirst resume",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert first_response.status_code == 200

    db_session.expire_all()

    candidate = (
        db_session.query(Candidate)
        .filter(Candidate.id == candidate_id)
        .first()
    )

    old_path = root / candidate.backend_resume_path
    assert old_path.exists()

    second_response = client.post(
        url,
        files={
            "file": (
                "second.pdf",
                b"%PDF-1.4\nSecond resume",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert second_response.status_code == 200

    db_session.expire_all()

    candidate = (
        db_session.query(Candidate)
        .filter(Candidate.id == candidate_id)
        .first()
    )

    new_path = root / candidate.backend_resume_path

    assert new_path.exists()
    assert new_path != old_path
    assert not old_path.exists()


def test_reject_non_pdf_extension(client, resume_storage):
    candidate_id, headers = create_test_candidate(client)

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/backend",
        files={
            "file": (
                "resume.txt",
                b"%PDF-1.4\nFake extension",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 415


def test_reject_invalid_pdf_signature(client, resume_storage):
    candidate_id, headers = create_test_candidate(client)

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/backend",
        files={
            "file": (
                "resume.pdf",
                b"This is not a PDF",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 400


def test_reject_resume_larger_than_5_mb(client, resume_storage):
    candidate_id, headers = create_test_candidate(client)

    oversized_content = b"%PDF-1.4\n" + (
        b"A" * (5 * 1024 * 1024)
    )

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/backend",
        files={
            "file": (
                "large.pdf",
                oversized_content,
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 413


def test_resume_candidate_not_found(client, resume_storage):
    headers = register_and_login(client)

    response = client.post(
        "/api/v1/resumes/99999/backend",
        files={
            "file": (
                "resume.pdf",
                b"%PDF-1.4\nTest PDF",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 404


def test_invalid_resume_type(client, resume_storage):
    candidate_id, headers = create_test_candidate(client)

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/unknown",
        files={
            "file": (
                "resume.pdf",
                b"%PDF-1.4\nTest PDF",
                "application/pdf",
            )
        },
        headers=headers,
    )

    assert response.status_code == 400


def test_resume_upload_requires_authentication(client, resume_storage):
    response = client.post(
        "/api/v1/resumes/1/backend",
        files={
            "file": (
                "resume.pdf",
                b"%PDF-1.4\nTest PDF",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 401


def test_user_cannot_upload_resume_for_another_users_candidate(
    client,
    db_session,
    resume_storage,
):
    root, storage_dir = resume_storage

    candidate_id, owner_headers = create_test_candidate(
        client,
        email="resume-owner@example.com",
    )

    other_headers = register_and_login(
        client,
        email="resume-other@example.com",
    )

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/backend",
        files={
            "file": (
                "unauthorized.pdf",
                b"%PDF-1.4\nUnauthorized upload",
                "application/pdf",
            )
        },
        headers=other_headers,
    )

    assert response.status_code == 404

    db_session.expire_all()

    candidate = (
        db_session.query(Candidate)
        .filter(Candidate.id == candidate_id)
        .first()
    )

    assert candidate.backend_resume_path is None
    assert not (storage_dir / str(candidate_id)).exists()


def test_resume_upload_does_not_require_file_read_for_unauthorized_user(
    client,
    resume_storage,
):
    candidate_id, _ = create_test_candidate(client)

    other_headers = register_and_login(
        client,
        email="resume-attacker@example.com",
    )

    response = client.post(
        f"/api/v1/resumes/{candidate_id}/backend",
        files={
            "file": (
                "unauthorized.pdf",
                b"%PDF-1.4\nUnauthorized upload",
                "application/pdf",
            )
        },
        headers=other_headers,
    )

    assert response.status_code == 404