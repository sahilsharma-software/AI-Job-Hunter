def register_and_login(client, email="agent.test@example.com"):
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


def candidate_payload():
    return {
        "full_name": "Agent Test Candidate",
        "email": "agent.test@example.com",
        "phone": "9876543210",
        "education": "B.Tech Computer Science",
        "university": "Test University",
        "graduation_year": 2027,
        "cgpa": "8.48",
        "skills": ["Python", "FastAPI"],
        "experience_years": 0,
        "preferred_roles": ["Python Backend Developer"],
        "preferred_locations": ["Bangalore"],
    }


def create_candidate(client, email="agent.test@example.com"):
    headers = register_and_login(client, email)

    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(),
        headers=headers,
    )

    assert response.status_code == 201

    return response.json()["id"], headers


def settings_payload(candidate_id):
    return {
        "candidate_id": candidate_id,
        "auto_submit_enabled": False,
        "daily_application_limit": 5,
        "minimum_match_score": 75,
        "require_approval_for_unknown_questions": True,
        "allowed_job_sources": ["manual"],
    }


def test_create_agent_settings(client):
    candidate_id, headers = create_candidate(client)

    response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(candidate_id),
        headers=headers,
    )

    assert response.status_code == 201

    data = response.json()
    assert data["candidate_id"] == candidate_id
    assert data["auto_submit_enabled"] is False
    assert data["daily_application_limit"] == 5
    assert data["minimum_match_score"] == 75


def test_get_agent_settings(client):
    candidate_id, headers = create_candidate(client)

    create_response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(candidate_id),
        headers=headers,
    )
    assert create_response.status_code == 201

    response = client.get(
        f"/api/v1/agent-settings/{candidate_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["candidate_id"] == candidate_id


def test_update_agent_settings(client):
    candidate_id, headers = create_candidate(client)

    create_response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(candidate_id),
        headers=headers,
    )
    assert create_response.status_code == 201

    updated_payload = {
        "auto_submit_enabled": False,
        "daily_application_limit": 10,
        "minimum_match_score": 85,
        "require_approval_for_unknown_questions": True,
        "allowed_job_sources": ["manual", "greenhouse"],
    }

    response = client.put(
        f"/api/v1/agent-settings/{candidate_id}",
        json=updated_payload,
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()
    assert data["daily_application_limit"] == 10
    assert data["minimum_match_score"] == 85
    assert "greenhouse" in data["allowed_job_sources"]


def test_duplicate_agent_settings(client):
    candidate_id, headers = create_candidate(client)
    payload = settings_payload(candidate_id)

    first_response = client.post(
        "/api/v1/agent-settings/",
        json=payload,
        headers=headers,
    )

    second_response = client.post(
        "/api/v1/agent-settings/",
        json=payload,
        headers=headers,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_agent_settings_candidate_not_found(client):
    headers = register_and_login(client)

    response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(99999),
        headers=headers,
    )

    assert response.status_code == 404


def test_invalid_daily_application_limit(client):
    candidate_id, headers = create_candidate(client)
    payload = settings_payload(candidate_id)
    payload["daily_application_limit"] = 0

    response = client.post(
        "/api/v1/agent-settings/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422


def test_invalid_match_score(client):
    candidate_id, headers = create_candidate(client)
    payload = settings_payload(candidate_id)
    payload["minimum_match_score"] = 150

    response = client.post(
        "/api/v1/agent-settings/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422


def test_agent_settings_not_found(client):
    candidate_id, headers = create_candidate(client)

    response = client.get(
        f"/api/v1/agent-settings/{candidate_id}",
        headers=headers,
    )

    assert response.status_code == 404


def test_agent_settings_create_requires_authentication(client):
    response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(99999),
    )

    assert response.status_code == 401


def test_agent_settings_get_requires_authentication(client):
    response = client.get(
        "/api/v1/agent-settings/1",
    )

    assert response.status_code == 401


def test_agent_settings_update_requires_authentication(client):
    response = client.put(
        "/api/v1/agent-settings/1",
        json={"daily_application_limit": 10},
    )

    assert response.status_code == 401


def test_user_cannot_create_settings_for_another_users_candidate(client):
    candidate_id, _ = create_candidate(
        client,
        email="owner@example.com",
    )

    other_headers = register_and_login(
        client,
        email="other@example.com",
    )

    response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(candidate_id),
        headers=other_headers,
    )

    assert response.status_code == 404


def test_user_cannot_get_another_users_settings(client):
    candidate_id, owner_headers = create_candidate(
        client,
        email="owner@example.com",
    )

    create_response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(candidate_id),
        headers=owner_headers,
    )
    assert create_response.status_code == 201

    other_headers = register_and_login(
        client,
        email="other@example.com",
    )

    response = client.get(
        f"/api/v1/agent-settings/{candidate_id}",
        headers=other_headers,
    )

    assert response.status_code == 404


def test_user_cannot_update_another_users_settings(client):
    candidate_id, owner_headers = create_candidate(
        client,
        email="owner@example.com",
    )

    create_response = client.post(
        "/api/v1/agent-settings/",
        json=settings_payload(candidate_id),
        headers=owner_headers,
    )
    assert create_response.status_code == 201

    other_headers = register_and_login(
        client,
        email="other@example.com",
    )

    response = client.put(
        f"/api/v1/agent-settings/{candidate_id}",
        json={"daily_application_limit": 20},
        headers=other_headers,
    )

    assert response.status_code == 404