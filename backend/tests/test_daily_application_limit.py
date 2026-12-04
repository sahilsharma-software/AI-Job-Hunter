
from app.models.agent_settings import AgentSettings
from app.models.application import Application

from test_applications import (
    create_saved_application,
    create_job,
    request_approval,
)


def test_daily_application_limit_blocks_extra_approval(
    client,
    db_session,
):
    candidate, first_job, first_application_id = (
        create_saved_application(client, db_session)
    )

    settings = (
        db_session.query(AgentSettings)
        .filter(AgentSettings.candidate_id == candidate.id)
        .first()
    )
    settings.daily_application_limit = 1
    db_session.commit()

    second_job = create_job(
        db_session,
        source_job_id="test-job-2",
        job_url="https://test-company.example/jobs/2",
    )

    second_application_response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": second_job.id,
        },
    )

    assert second_application_response.status_code == 201

    second_application_id = second_application_response.json()["id"]

    first_request = request_approval(
        client,
        first_application_id,
    )
    second_request = request_approval(
        client,
        second_application_id,
    )

    assert first_request.status_code == 200
    assert second_request.status_code == 200

    first_approval = client.post(
        f"/api/v1/applications/{first_application_id}/approve"
    )

    assert first_approval.status_code == 200

    second_approval = client.post(
        f"/api/v1/applications/{second_application_id}/approve"
    )

    assert second_approval.status_code == 409
    assert second_approval.json()["detail"].startswith(
        "Daily application approval limit reached:"
    )

    db_session.expire_all()

    second_application = (
        db_session.query(Application)
        .filter(Application.id == second_application_id)
        .first()
    )

    assert second_application.status == "PENDING_APPROVAL"
    assert second_application.approval_status == "PENDING"


def test_applied_application_still_consumes_daily_quota(
    client,
    db_session,
):
    candidate, first_job, first_application_id = (
        create_saved_application(client, db_session)
    )

    settings = (
        db_session.query(AgentSettings)
        .filter(AgentSettings.candidate_id == candidate.id)
        .first()
    )
    settings.daily_application_limit = 1
    db_session.commit()

    request = request_approval(client, first_application_id)
    assert request.status_code == 200

    approval = client.post(
        f"/api/v1/applications/{first_application_id}/approve"
    )
    assert approval.status_code == 200

    confirmation = client.post(
        f"/api/v1/applications/{first_application_id}/confirm-submission",
        json={},
    )
    assert confirmation.status_code == 200
    assert confirmation.json()["status"] == "APPLIED"

    second_job = create_job(
        db_session,
        source_job_id="test-job-2",
        job_url="https://test-company.example/jobs/2",
    )

    second_application_response = client.post(
        "/api/v1/applications",
        json={
            "candidate_id": candidate.id,
            "job_id": second_job.id,
        },
    )

    assert second_application_response.status_code == 201

    second_application_id = second_application_response.json()["id"]

    request = request_approval(client, second_application_id)
    assert request.status_code == 200

    second_approval = client.post(
        f"/api/v1/applications/{second_application_id}/approve"
    )

    assert second_approval.status_code == 409
    assert second_approval.json()["detail"].startswith(
        "Daily application approval limit reached:"
    )
