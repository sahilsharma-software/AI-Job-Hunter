from pathlib import Path
import pytest
import app.services.resume_service as resume_service
@pytest.fixture
def resume_library_storage(tmp_path, monkeypatch):
    storage_dir = tmp_path / "uploads" / "resumes"
    monkeypatch.setattr(resume_service, "BACKEND_ROOT", tmp_path)
    monkeypatch.setattr(resume_service, "RESUME_STORAGE_DIR", storage_dir)
    return tmp_path, storage_dir
def register_and_login(client, email):
    password = "StrongPassword123!"
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert register.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    return {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }
def create_candidate(client, email):
    headers = register_and_login(client, email)
    response = client.post(
        "/api/v1/candidates/",
        json={
            "full_name": "Resume Library Test",
            "email": email,
            "education": "B.Tech Computer Science",
            "graduation_year": 2027,
            "cgpa": "8.48",
            "skills": ["Python", "FastAPI", "PostgreSQL"],
            "experience_years": 0,
            "preferred_roles": ["Python Backend Developer"],
            "preferred_locations": ["Bangalore"],
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"], headers
def upload_library_resume(
    client,
    candidate_id,
    headers,
    name="Backend Resume",
    category="backend",
    filename="backend.pdf",
    content=b"%PDF-1.4\nFirst resume content",
):
    return client.post(
        f"/api/v1/resumes/library/{candidate_id}",
        data={
            "name": name,
            "category": category,
        },
        files={
            "file": (filename, content, "application/pdf"),
        },
        headers=headers,
    )
def test_create_and_list_library_resume(
    client,
    resume_library_storage,
):
    candidate_id, headers = create_candidate(
        client,
        "library-create@example.com",
    )
    response = upload_library_resume(
        client,
        candidate_id,
        headers,
        name="Python Backend Resume",
        category="BACKEND",
    )
    assert response.status_code == 201
    resume = response.json()
    assert resume["name"] == "Python Backend Resume"
    assert resume["category"] == "backend"
    assert resume["is_archived"] is False
    assert resume["current_version"]["version_number"] == 1
    assert resume["current_version"]["is_current"] is True
    assert len(resume["current_version"]["sha256"]) == 64
    assert len(resume["versions"]) == 1
    listing = client.get(
        f"/api/v1/resumes/library/{candidate_id}",
        headers=headers,
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    assert listing.json()[0]["id"] == resume["id"]
def test_add_version_preserves_previous_version_file(
    client,
    resume_library_storage,
):
    root, storage_dir = resume_library_storage
    candidate_id, headers = create_candidate(
        client,
        "library-version@example.com",
    )
    first_content = b"%PDF-1.4\nOriginal resume"
    second_content = b"%PDF-1.4\nUpdated resume"
    first_response = upload_library_resume(
        client,
        candidate_id,
        headers,
        content=first_content,
    )
    assert first_response.status_code == 201
    resume_id = first_response.json()["id"]
    first_version = first_response.json()["current_version"]
    second_response = client.post(
        f"/api/v1/resumes/library/{candidate_id}/{resume_id}/versions",
        files={
            "file": (
                "updated_backend.pdf",
                second_content,
                "application/pdf",
            )
        },
        headers=headers,
    )
    assert second_response.status_code == 200
    updated = second_response.json()
    assert len(updated["versions"]) == 2
    assert updated["current_version"]["version_number"] == 2
    assert updated["current_version"]["is_current"] is True
    version_flags = {
        item["version_number"]: item["is_current"]
        for item in updated["versions"]
    }
    assert version_flags == {
        1: False,
        2: True,
    }
    versions_response = client.get(
        f"/api/v1/resumes/library/{candidate_id}/{resume_id}/versions",
        headers=headers,
    )
    assert versions_response.status_code == 200
    versions = versions_response.json()
    assert [item["version_number"] for item in versions] == [2, 1]
    first_file = (
        root / storage_dir.relative_to(root) /
        str(candidate_id) /
        next(
            path.name
            for path in (storage_dir / str(candidate_id)).glob("library_*.pdf")
            if path.read_bytes() == first_content
        )
    )
    assert first_file.exists()
    assert first_file.read_bytes() == first_content
    assert first_version["version_number"] == 1
def test_update_resume_name_and_category(
    client,
    resume_library_storage,
):
    candidate_id, headers = create_candidate(
        client,
        "library-update@example.com",
    )
    created = upload_library_resume(
        client,
        candidate_id,
        headers,
    )
    resume_id = created.json()["id"]
    response = client.patch(
        f"/api/v1/resumes/library/{candidate_id}/{resume_id}",
        json={
            "name": "AI Engineering Resume",
            "category": "machine-learning",
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "AI Engineering Resume"
    assert response.json()["category"] == "machine-learning"
def test_archive_resume_and_include_archived_filter(
    client,
    resume_library_storage,
):
    candidate_id, headers = create_candidate(
        client,
        "library-archive@example.com",
    )
    created = upload_library_resume(
        client,
        candidate_id,
        headers,
    )
    resume_id = created.json()["id"]
    archive_response = client.patch(
        f"/api/v1/resumes/library/{candidate_id}/{resume_id}",
        json={"is_archived": True},
        headers=headers,
    )
    assert archive_response.status_code == 200
    assert archive_response.json()["is_archived"] is True
    normal_listing = client.get(
        f"/api/v1/resumes/library/{candidate_id}",
        headers=headers,
    )
    assert normal_listing.status_code == 200
    assert normal_listing.json() == []
    archived_listing = client.get(
        f"/api/v1/resumes/library/{candidate_id}",
        params={"include_archived": True},
        headers=headers,
    )
    assert archived_listing.status_code == 200
    assert len(archived_listing.json()) == 1
    assert archived_listing.json()[0]["is_archived"] is True
def test_cannot_add_version_to_archived_resume(
    client,
    resume_library_storage,
):
    candidate_id, headers = create_candidate(
        client,
        "library-archived-version@example.com",
    )
    created = upload_library_resume(
        client,
        candidate_id,
        headers,
    )
    resume_id = created.json()["id"]
    archive_response = client.patch(
        f"/api/v1/resumes/library/{candidate_id}/{resume_id}",
        json={"is_archived": True},
        headers=headers,
    )
    assert archive_response.status_code == 200
    response = client.post(
        f"/api/v1/resumes/library/{candidate_id}/{resume_id}/versions",
        files={
            "file": (
                "new.pdf",
                b"%PDF-1.4\nNew version",
                "application/pdf",
            )
        },
        headers=headers,
    )
    assert response.status_code == 400
    assert "archived" in response.json()["detail"].lower()
def test_library_requires_authentication(
    client,
    resume_library_storage,
):
    response = client.get("/api/v1/resumes/library/1")
    assert response.status_code == 401
def test_user_cannot_access_another_candidates_resume_library(
    client,
    resume_library_storage,
):
    candidate_id, _ = create_candidate(
        client,
        "library-owner@example.com",
    )
    _, other_headers = create_candidate(
        client,
        "library-other@example.com",
    )
    response = client.get(
        f"/api/v1/resumes/library/{candidate_id}",
        headers=other_headers,
    )
    assert response.status_code == 404
def test_library_rejects_non_pdf_extension(
    client,
    resume_library_storage,
):
    candidate_id, headers = create_candidate(
        client,
        "library-invalid-extension@example.com",
    )
    response = upload_library_resume(
        client,
        candidate_id,
        headers,
        filename="resume.txt",
        content=b"Not a PDF",
    )
    assert response.status_code == 415
def test_library_rejects_invalid_pdf_signature(
    client,
    resume_library_storage,
):
    candidate_id, headers = create_candidate(
        client,
        "library-invalid-content@example.com",
    )
    response = upload_library_resume(
        client,
        candidate_id,
        headers,
        filename="invalid.pdf",
        content=b"This is not a PDF file",
    )
    assert response.status_code == 400
