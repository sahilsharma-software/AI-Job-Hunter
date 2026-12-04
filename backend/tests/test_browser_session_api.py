from types import SimpleNamespace

import pytest

from app.services.browser_session_manager import BrowserSessionManager
from app.models.application import Application
from app.models.candidate import Candidate
from app.models.job import Job


REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"


def register_and_login(client, email):
    password = "StrongPassword123!"

    register_response = client.post(
        REGISTER_URL,
        json={
            "email": email,
            "password": password,
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        LOGIN_URL,
        data={
            "username": email,
            "password": password,
        },
    )
    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    me_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_response.status_code == 200

    return {
        "id": me_response.json()["id"],
        "headers": {"Authorization": f"Bearer {token}"},
    }


class FakeAssistant:
    """Simulates form inspection and filling without launching a browser."""

    def __init__(self):
        self.closed = False
        self.filled_ids = []

    def inspect_and_map(self, url, candidate):
        return {
            "navigation": {
                "url": url,
                "title": "Test Application",
                "http_status": 200,
            },
            "inspection": {
                "fields": [
                    {
                        "field_id": "field-0",
                        "tag": "input",
                        "type": "text",
                    },
                    {
                        "field_id": "field-1",
                        "tag": "input",
                        "type": "text",
                    },
                ],
                "actions": [],
            },
            "mapping": {
                "fields": [
                    {
                        "field": {"field_id": "field-0"},
                        "status": "MATCHED",
                        "value": candidate.full_name,
                    },
                    {
                        "field": {"field_id": "field-1"},
                        "status": "REVIEW_REQUIRED",
                        "value": None,
                    },
                ],
                "summary": {
                    "matched": 1,
                    "review_required": 1,
                },
            },
            "submission_performed": False,
        }

    def fill_approved_fields(self, approved_field_ids):
        self.filled_ids = list(approved_field_ids)

        return {
            "results": [
                {
                    "field_id": field_id,
                    "status": "FILLED",
                    "reason": "Test fill successful.",
                }
                for field_id in approved_field_ids
            ],
            "filled_count": len(approved_field_ids),
            "rejected_count": 0,
            "failed_count": 0,
            "submission_performed": False,
        }

    def close(self):
        self.closed = True


def create_saved_application(db_session, user_id, suffix="owner"):
    candidate = Candidate(
        user_id=user_id,
        full_name=f"Browser API Test Candidate {suffix}",
        email=f"browser-api-{suffix}@example.com",
        education="B.Tech CSE",
        university="Test University",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        experience_years=0,
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
    )

    job = Job(
        company="Browser API Test Company",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python and FastAPI developer role.",
        job_url="https://example.com/application",
        source="manual",
        source_job_id=f"browser-api-test-job-{suffix}",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"],
    )

    db_session.add_all([candidate, job])
    db_session.commit()

    db_session.refresh(candidate)
    db_session.refresh(job)

    application = Application(
        candidate_id=candidate.id,
        job_id=job.id,
    )

    db_session.add(application)
    db_session.commit()
    db_session.refresh(application)

    return candidate, job, application


@pytest.fixture
def api_manager(client):
    assistants = []

    def assistant_factory():
        assistant = FakeAssistant()
        assistants.append(assistant)
        return assistant

    manager = BrowserSessionManager(
        assistant_factory=assistant_factory,
        session_ttl_seconds=60,
        cleanup_interval_seconds=0,
    )

    client.app.state.browser_session_manager = manager

    yield manager, assistants

    manager.shutdown()


def test_complete_browser_session_api_workflow(
    client,
    db_session,
    api_manager,
):
    manager, assistants = api_manager
    owner = register_and_login(client, "browser-session-owner@example.com")

    candidate, job, application = create_saved_application(
        db_session,
        owner["id"],
    )

    headers = owner["headers"]

    create_response = client.post(
        f"/api/v1/browser-automation/{application.id}/sessions",
        headers=headers,
    )

    assert create_response.status_code == 200

    created = create_response.json()
    session_id = created["session_id"]

    assert session_id
    assert created["application_id"] == application.id
    assert created["candidate_id"] == candidate.id
    assert created["job_title"] == job.title
    assert created["company"] == job.company
    assert created["submission_performed"] is False
    assert len(assistants) == 1

    get_response = client.get(
        f"/api/v1/browser-automation/sessions/{session_id}",
        headers=headers,
    )

    assert get_response.status_code == 200

    session_data = get_response.json()

    assert session_data["session_id"] == session_id
    assert len(session_data["inspection"]["fields"]) == 2
    assert len(session_data["mapping"]["fields"]) == 2
    assert session_data["approved_field_ids"] == []

    invalid_approval = client.post(
        f"/api/v1/browser-automation/sessions/{session_id}/approve",
        json={"field_ids": ["field-1"]},
        headers=headers,
    )

    assert invalid_approval.status_code == 422

    approval_response = client.post(
        f"/api/v1/browser-automation/sessions/{session_id}/approve",
        json={"field_ids": ["field-0"]},
        headers=headers,
    )

    assert approval_response.status_code == 200

    approval_data = approval_response.json()

    assert approval_data["approved_field_ids"] == ["field-0"]
    assert approval_data["approved_count"] == 1
    assert approval_data["submission_performed"] is False

    fill_response = client.post(
        f"/api/v1/browser-automation/sessions/{session_id}/fill",
        headers=headers,
    )

    assert fill_response.status_code == 200

    fill_data = fill_response.json()

    assert fill_data["filled_count"] == 1
    assert fill_data["rejected_count"] == 0
    assert fill_data["failed_count"] == 0
    assert fill_data["submission_performed"] is False
    assert assistants[0].filled_ids == ["field-0"]

    second_fill = client.post(
        f"/api/v1/browser-automation/sessions/{session_id}/fill",
        headers=headers,
    )

    assert second_fill.status_code == 422

    close_response = client.delete(
        f"/api/v1/browser-automation/sessions/{session_id}",
        headers=headers,
    )

    assert close_response.status_code == 200
    assert close_response.json()["closed"] is True
    assert close_response.json()["submission_performed"] is False

    assert assistants[0].closed is True
    assert manager.active_session_count == 0

    after_close = client.get(
        f"/api/v1/browser-automation/sessions/{session_id}",
        headers=headers,
    )

    assert after_close.status_code == 404

    db_session.refresh(application)

    assert application.status == "SAVED"
    assert application.approval_status == "NOT_REQUESTED"


def test_other_user_cannot_access_or_control_browser_session(
    client,
    db_session,
    api_manager,
):
    owner = register_and_login(client, "browser-session-owner2@example.com")
    other_user = register_and_login(
        client,
        "browser-session-other@example.com",
    )

    _, _, application = create_saved_application(
        db_session,
        owner["id"],
        suffix="owner2",
    )

    create_response = client.post(
        f"/api/v1/browser-automation/{application.id}/sessions",
        headers=owner["headers"],
    )

    assert create_response.status_code == 200

    session_id = create_response.json()["session_id"]

    session_url = f"/api/v1/browser-automation/sessions/{session_id}"

    get_response = client.get(
        session_url,
        headers=other_user["headers"],
    )
    assert get_response.status_code == 404

    approve_response = client.post(
        f"{session_url}/approve",
        json={"field_ids": ["field-0"]},
        headers=other_user["headers"],
    )
    assert approve_response.status_code == 404

    fill_response = client.post(
        f"{session_url}/fill",
        headers=other_user["headers"],
    )
    assert fill_response.status_code == 404

    close_response = client.delete(
        session_url,
        headers=other_user["headers"],
    )
    assert close_response.status_code == 404

    # The legitimate owner still has access and can close the session.
    owner_get = client.get(
        session_url,
        headers=owner["headers"],
    )
    assert owner_get.status_code == 200

    owner_close = client.delete(
        session_url,
        headers=owner["headers"],
    )
    assert owner_close.status_code == 200


def test_user_cannot_create_session_for_another_users_application(
    client,
    db_session,
    api_manager,
):
    owner = register_and_login(client, "browser-app-owner@example.com")
    other_user = register_and_login(client, "browser-app-other@example.com")

    _, _, application = create_saved_application(
        db_session,
        owner["id"],
        suffix="ownership",
    )

    response = client.post(
        f"/api/v1/browser-automation/{application.id}/sessions",
        headers=other_user["headers"],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found"


def test_create_session_for_nonexistent_application_returns_404(
    client,
    api_manager,
):
    user = register_and_login(client, "browser-session-missing@example.com")

    response = client.post(
        "/api/v1/browser-automation/999999/sessions",
        headers=user["headers"],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found"


def test_get_unknown_session_returns_404(client, api_manager):
    user = register_and_login(client, "browser-session-unknown@example.com")

    response = client.get(
        "/api/v1/browser-automation/sessions/unknown-session",
        headers=user["headers"],
    )

    assert response.status_code == 404


def test_approval_requires_valid_request_body(client, api_manager):
    user = register_and_login(client, "browser-session-validation@example.com")

    response = client.post(
        "/api/v1/browser-automation/sessions/unknown-session/approve",
        json={"field_ids": ["field-0"], "unexpected": "value"},
        headers=user["headers"],
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("post", "/api/v1/browser-automation/999999/inspect-form", {}),
        ("post", "/api/v1/browser-automation/999999/sessions", {}),
        ("get", "/api/v1/browser-automation/sessions/unknown-session", {}),
        (
            "post",
            "/api/v1/browser-automation/sessions/unknown-session/approve",
            {"json": {"field_ids": ["field-0"]}},
        ),
        ("post", "/api/v1/browser-automation/sessions/unknown-session/fill", {}),
        ("delete", "/api/v1/browser-automation/sessions/unknown-session", {}),
    ],
)
def test_browser_endpoints_require_authentication(
    client,
    api_manager,
    method,
    path,
    kwargs,
):
    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401