
from app.models.candidate import Candidate
from app.models.job import Job
from app.models.agent_settings import AgentSettings
from app.models.application import Application


def register_and_login(client, email="candidate-owner@example.com"):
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
    headers = {"Authorization": f"Bearer {token}"}
    client.headers.update(headers)

    me_response = client.get("/api/v1/auth/me")
    assert me_response.status_code == 200

    return me_response.json()["id"]


def create_candidate(db_session, user_id, **overrides):
    data = {
        "user_id": user_id,
        "full_name": "Test Candidate",
        "education": "B.Tech CSE",
        "graduation_year": 2027,
        "skills": ["Python", "FastAPI"],
        "experience_years": 0,
        "preferred_roles": ["Python Backend Developer"],
        "preferred_locations": ["Bangalore"],
    }
    data.update(overrides)

    candidate = Candidate(**data)
    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"],
    )
    db_session.add(settings)
    db_session.commit()

    return candidate


def create_job(db_session, **overrides):
    data = {
        "company": "Test Company",
        "title": "Python Backend Developer",
        "location": "Bangalore",
        "description": (
            "Python Backend Developer. "
            "Freshers can apply. Python and FastAPI required."
        ),
        "job_url": "https://test-company.example/jobs/1",
        "source": "manual",
        "source_job_id": "test-job-1",
        "min_experience": 0,
        "max_experience": 2,
        "is_active": True,
        "required_skills": ["Python", "FastAPI"],
    }
    data.update(overrides)

    job = Job(**data)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    return job


def create_saved_application(client, db_session):
    user_id = register_and_login(client)
    candidate = create_candidate(db_session, user_id)
    job = create_job(db_session)

    response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
        },
    )

    assert response.status_code == 201

    return candidate, job, response.json()["id"]


def request_approval(client, application_id):
    return client.patch(
        f"/api/v1/applications/{application_id}/status",
        json={"status": "PENDING_APPROVAL"},
    )


def test_create_application(client, db_session):
    user_id = register_and_login(client)
    candidate = create_candidate(db_session, user_id)
    job = create_job(db_session)

    response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
            "resume_type": None,
            "notes": "Test application",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["candidate_id"] == candidate.id
    assert data["job_id"] == job.id
    assert data["status"] == "SAVED"
    assert data["approval_status"] == "NOT_REQUESTED"
    assert data["approved_at"] is None
    assert data["notes"] == "Test application"
    assert data["applied_at"] is None


def test_get_candidate_applications(client, db_session):
    candidate, job, application_id = create_saved_application(
        client,
        db_session,
    )

    response = client.get(
        f"/api/v1/applications/candidate/{candidate.id}"
    )

    assert response.status_code == 200

    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == application_id
    assert data[0]["candidate_id"] == candidate.id
    assert data[0]["job_id"] == job.id
    assert data[0]["status"] == "SAVED"
    assert data[0]["approval_status"] == "NOT_REQUESTED"


def test_update_application_status_to_applied(client, db_session):
    _, _, application_id = create_saved_application(
        client,
        db_session,
    )

    approval_request = request_approval(client, application_id)

    assert approval_request.status_code == 200
    assert approval_request.json()["status"] == "PENDING_APPROVAL"
    assert approval_request.json()["approval_status"] == "PENDING"

    approval_response = client.post(
        f"/api/v1/applications/{application_id}/approve"
    )

    assert approval_response.status_code == 200
    assert approval_response.json()["status"] == "APPROVED"
    assert approval_response.json()["approval_status"] == "APPROVED"
    assert approval_response.json()["approved_at"] is not None

    submission_response = client.post(
        f"/api/v1/applications/{application_id}/confirm-submission",
        json={
            "external_application_id": "test-external-id",
            "notes": "External submission confirmed for testing",
        },
    )

    assert submission_response.status_code == 200

    data = submission_response.json()
    assert data["status"] == "APPLIED"
    assert data["approval_status"] == "APPROVED"
    assert data["external_application_id"] == "test-external-id"
    assert data["applied_at"] is not None


def test_duplicate_application_returns_conflict(client, db_session):
    user_id = register_and_login(client)
    candidate = create_candidate(db_session, user_id)
    job = create_job(db_session)

    payload = {
        "candidate_id": candidate.id,
        "job_id": job.id,
    }

    first_response = client.post(
        "/api/v1/applications",
        json=payload,
    )

    second_response = client.post(
        "/api/v1/applications",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_application_for_missing_candidate_returns_not_found(
    client,
    db_session,
):
    register_and_login(client)
    job = create_job(db_session)

    response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": 999999,
            "job_id": job.id,
        },
    )

    assert response.status_code == 404


def test_application_for_missing_job_returns_not_found(
    client,
    db_session,
):
    user_id = register_and_login(client)
    candidate = create_candidate(db_session, user_id)

    response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": 999999,
        },
    )

    assert response.status_code == 404


def test_inactive_job_application_returns_conflict(client, db_session):
    user_id = register_and_login(client)
    candidate = create_candidate(db_session, user_id)
    job = create_job(db_session, is_active=False)

    response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
        },
    )

    assert response.status_code == 409


def test_direct_applied_status_is_rejected(client, db_session):
    _, _, application_id = create_saved_application(
        client,
        db_session,
    )

    response = client.patch(
        f"/api/v1/applications/{application_id}/status",
        json={"status": "APPLIED"},
    )

    assert response.status_code == 422


def test_get_application_history(client, db_session):
    _, _, application_id = create_saved_application(
        client,
        db_session,
    )

    approval_request = request_approval(client, application_id)
    assert approval_request.status_code == 200

    approval_response = client.post(
        f"/api/v1/applications/{application_id}/approve"
    )
    assert approval_response.status_code == 200

    submission_response = client.post(
        f"/api/v1/applications/{application_id}/confirm-submission",
        json={
            "external_application_id": "history-test-id",
        },
    )
    assert submission_response.status_code == 200

    response = client.get(
        f"/api/v1/applications/{application_id}/history"
    )

    assert response.status_code == 200

    history = response.json()

    assert len(history) == 4

    assert history[0]["old_status"] is None
    assert history[0]["new_status"] == "SAVED"

    assert history[1]["old_status"] == "SAVED"
    assert history[1]["new_status"] == "PENDING_APPROVAL"

    assert history[2]["old_status"] == "PENDING_APPROVAL"
    assert history[2]["new_status"] == "APPROVED"

    assert history[3]["old_status"] == "APPROVED"
    assert history[3]["new_status"] == "APPLIED"


def test_get_history_for_missing_application_returns_404(client):
    register_and_login(client)

    response = client.get(
        "/api/v1/applications/999999/history"
    )

    assert response.status_code == 404


def test_approval_without_pending_request_returns_conflict(
    client,
    db_session,
):
    _, _, application_id = create_saved_application(
        client,
        db_session,
    )

    response = client.post(
        f"/api/v1/applications/{application_id}/approve"
    )

    assert response.status_code == 409


def test_reject_application(client, db_session):
    _, _, application_id = create_saved_application(
        client,
        db_session,
    )

    approval_request = request_approval(client, application_id)
    assert approval_request.status_code == 200

    response = client.post(
        f"/api/v1/applications/{application_id}/reject",
        params={"notes": "Not approved"},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "REJECTED"
    assert data["approval_status"] == "REJECTED"


def test_unapproved_source_blocks_approval_request(
    client,
    db_session,
):
    candidate, job, application_id = create_saved_application(
        client,
        db_session,
    )

    settings = db_session.query(AgentSettings).filter(
        AgentSettings.candidate_id == candidate.id
    ).first()

    settings.allowed_job_sources = ["greenhouse"]
    db_session.commit()

    response = request_approval(client, application_id)

    assert response.status_code == 409
    assert "not approved" in response.json()["detail"]

    application = db_session.query(Application).filter_by(
        id=application_id
    ).first()
    db_session.refresh(application)


def test_low_match_score_blocks_approval_request(
    client,
    db_session,
):
    candidate, job, application_id = create_saved_application(
        client,
        db_session,
    )

    settings = db_session.query(AgentSettings).filter(
        AgentSettings.candidate_id == candidate.id
    ).first()

    settings.minimum_match_score = 101
    db_session.commit()

    response = request_approval(client, application_id)

    assert response.status_code == 409
    assert "below" in response.json()["detail"]


def test_experience_mismatch_blocks_approval_request(
    client,
    db_session,
):
    candidate, job, application_id = create_saved_application(
        client,
        db_session,
    )

    candidate.experience_years = 5
    db_session.commit()

    response = request_approval(client, application_id)

    assert response.status_code == 409
    assert "experience requirement" in response.json()["detail"]


def test_changed_settings_block_final_approval(
    client,
    db_session,
):
    candidate, job, application_id = create_saved_application(
        client,
        db_session,
    )

    approval_request = request_approval(client, application_id)
    assert approval_request.status_code == 200

    settings = db_session.query(AgentSettings).filter(
        AgentSettings.candidate_id == candidate.id
    ).first()

    settings.allowed_job_sources = []
    db_session.commit()

    response = client.post(
        f"/api/v1/applications/{application_id}/approve"
    )

    assert response.status_code == 409
    assert "not approved" in response.json()["detail"]


def test_application_endpoints_require_authentication(
    client,
    db_session,
):
    job = create_job(db_session)

    create_response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": 1,
            "job_id": job.id,
        },
    )
    list_response = client.get(
        "/api/v1/applications/candidate/1"
    )
    history_response = client.get(
        "/api/v1/applications/1/history"
    )
    approval_response = client.post(
        "/api/v1/applications/1/approve"
    )

    assert create_response.status_code == 401
    assert list_response.status_code == 401
    assert history_response.status_code == 401
    assert approval_response.status_code == 401


def test_user_cannot_access_or_modify_another_users_application(
    client,
    db_session,
):
    owner_id = register_and_login(
        client,
        "application-owner@example.com",
    )
    candidate = create_candidate(db_session, owner_id)
    job = create_job(db_session)

    create_response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
        },
    )
    assert create_response.status_code == 201

    application_id = create_response.json()["id"]

    # Switch the client to a different authenticated user.
    register_and_login(
        client,
        "different-user@example.com",
    )

    list_response = client.get(
        f"/api/v1/applications/candidate/{candidate.id}"
    )
    get_history_response = client.get(
        f"/api/v1/applications/{application_id}/history"
    )
    status_response = client.patch(
        f"/api/v1/applications/{application_id}/status",
        json={"status": "PENDING_APPROVAL"},
    )
    approval_response = client.post(
        f"/api/v1/applications/{application_id}/approve"
    )
    reject_response = client.post(
        f"/api/v1/applications/{application_id}/reject",
        params={"notes": "Unauthorized attempt"},
    )
    confirm_response = client.post(
        f"/api/v1/applications/{application_id}/confirm-submission",
        json={},
    )
    foreign_create_response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": job.id,
        },
    )

    assert list_response.status_code == 404
    assert get_history_response.status_code == 404
    assert status_response.status_code == 404
    assert approval_response.status_code == 404
    assert reject_response.status_code == 404
    assert confirm_response.status_code == 404
    assert foreign_create_response.status_code == 404

    # Verify that the foreign user's attempts changed nothing.
    db_session.expire_all()
    application = db_session.query(Application).filter_by(
        id=application_id
    ).first()

    assert application.status == "SAVED"
    assert application.approval_status == "NOT_REQUESTED"
