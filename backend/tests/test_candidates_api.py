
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
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }


def candidate_payload(
    full_name="Test Candidate",
    email="candidate@example.com",
):
    return {
        "full_name": full_name,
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
        json=candidate_payload(email=candidate_email),
        headers=headers,
    )

    assert response.status_code == 201

    return response.json()["id"], headers


def test_create_candidate_success(client):
    headers = register_and_login(client, "candidate1@example.com")

    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(),
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["full_name"] == "Test Candidate"
    assert "id" in response.json()


def test_unauthenticated_candidate_creation_rejected(client):
    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(),
    )

    assert response.status_code == 401


def test_unauthenticated_candidate_read_rejected(client):
    response = client.get("/api/v1/candidates/1")

    assert response.status_code == 401


def test_unauthenticated_candidate_update_rejected(client):
    response = client.put(
        "/api/v1/candidates/1",
        json=candidate_payload(),
    )

    assert response.status_code == 401


def test_user_cannot_create_duplicate_candidate_profile(client):
    headers = register_and_login(client, "duplicate@example.com")

    first_response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(),
        headers=headers,
    )
    assert first_response.status_code == 201

    second_response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(
            full_name="Second Candidate",
            email="second@example.com",
        ),
        headers=headers,
    )

    assert second_response.status_code == 409


def test_user_cannot_read_another_users_candidate(client):
    candidate_id, _ = create_candidate(
        client,
        "owner@example.com",
        "owner.candidate@example.com",
    )

    other_user_headers = register_and_login(
        client,
        "other@example.com",
    )

    response = client.get(
        f"/api/v1/candidates/{candidate_id}",
        headers=other_user_headers,
    )

    assert response.status_code == 404


def test_user_cannot_update_another_users_candidate(client):
    candidate_id, owner_headers = create_candidate(
        client,
        "owner2@example.com",
        "owner2.candidate@example.com",
    )

    other_user_headers = register_and_login(
        client,
        "other2@example.com",
    )

    response = client.put(
        f"/api/v1/candidates/{candidate_id}",
        json=candidate_payload(
            full_name="Unauthorized Modification",
            email="modified@example.com",
        ),
        headers=other_user_headers,
    )

    assert response.status_code == 404

    # Verify the original candidate was not modified.
    verify_response = client.get(
        f"/api/v1/candidates/{candidate_id}",
        headers=owner_headers,
    )

    assert verify_response.status_code == 200
    assert verify_response.json()["full_name"] == "Test Candidate"


def test_candidate_owner_can_read_and_update_own_profile(client):
    candidate_id, headers = create_candidate(
        client,
        "valid.owner@example.com",
        "valid.candidate@example.com",
    )

    read_response = client.get(
        f"/api/v1/candidates/{candidate_id}",
        headers=headers,
    )

    assert read_response.status_code == 200

    update_response = client.put(
        f"/api/v1/candidates/{candidate_id}",
        json=candidate_payload(
            full_name="Updated Candidate",
            email="updated.candidate@example.com",
        ),
        headers=headers,
    )

    assert update_response.status_code == 200
    assert update_response.json()["full_name"] == "Updated Candidate"


def test_authenticated_user_can_get_own_candidate_profile(client):
    candidate_id, headers = create_candidate(
        client,
        "me.owner@example.com",
        "me.candidate@example.com",
    )

    response = client.get(
        "/api/v1/candidates/me",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == candidate_id
    assert response.json()["email"] == "me.candidate@example.com"


def test_unauthenticated_current_candidate_read_rejected(client):
    response = client.get("/api/v1/candidates/me")

    assert response.status_code == 401


def test_current_candidate_returns_404_when_profile_missing(client):
    headers = register_and_login(
        client,
        "no.profile@example.com",
    )

    response = client.get(
        "/api/v1/candidates/me",
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Candidate profile not found."


