
def register_and_login(client, email):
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

    return {
        "Authorization": (
            f"Bearer {login_response.json()['access_token']}"
        )
    }


def candidate_payload(email):
    return {
        "full_name": "Test Candidate",
        "email": email,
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


def create_candidate(client, user_email, candidate_email):
    headers = register_and_login(client, user_email)

    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(candidate_email),
        headers=headers,
    )

    assert response.status_code == 201

    return response.json()["id"], headers


def test_unauthenticated_matching_access_rejected(client):
    response = client.get("/api/v1/matching/1")

    assert response.status_code == 401


def test_user_cannot_access_another_users_matching(client):
    candidate_id, _ = create_candidate(
        client,
        "matching.owner@example.com",
        "matching.owner.candidate@example.com",
    )

    other_user_headers = register_and_login(
        client,
        "matching.other@example.com",
    )

    response = client.get(
        f"/api/v1/matching/{candidate_id}",
        headers=other_user_headers,
    )

    assert response.status_code == 404


def test_nonexistent_candidate_matching_returns_404(client):
    headers = register_and_login(
        client,
        "matching.missing@example.com",
    )

    response = client.get(
        "/api/v1/matching/999999",
        headers=headers,
    )

    assert response.status_code == 404


def test_candidate_without_agent_settings_returns_404(client):
    candidate_id, headers = create_candidate(
        client,
        "matching.settings@example.com",
        "matching.settings.candidate@example.com",
    )

    response = client.get(
        f"/api/v1/matching/{candidate_id}",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Agent settings not found"
