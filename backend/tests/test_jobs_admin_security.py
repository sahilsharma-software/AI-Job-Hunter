
def register_and_login(client, email):
    password = "StrongPassword123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": password,
        },
    )
    assert login_response.status_code == 200

    return {
        "Authorization": (
            f"Bearer {login_response.json()['access_token']}"
        )
    }


def test_unauthenticated_user_cannot_create_job(client):
    response = client.post("/api/v1/jobs/", json={})
    assert response.status_code == 401


def test_normal_user_cannot_create_job(client):
    headers = register_and_login(client, "normal-create@example.com")

    response = client.post(
        "/api/v1/jobs/",
        json={},
        headers=headers,
    )
    assert response.status_code == 403


def test_unauthenticated_user_cannot_update_job(client):
    response = client.put("/api/v1/jobs/1", json={})
    assert response.status_code == 401


def test_normal_user_cannot_update_job(client):
    headers = register_and_login(client, "normal-update@example.com")

    response = client.put(
        "/api/v1/jobs/1",
        json={},
        headers=headers,
    )
    assert response.status_code == 403


def test_unauthenticated_user_cannot_delete_job(client):
    response = client.delete("/api/v1/jobs/1")
    assert response.status_code == 401


def test_normal_user_cannot_delete_job(client):
    headers = register_and_login(client, "normal-delete@example.com")

    response = client.delete(
        "/api/v1/jobs/1",
        headers=headers,
    )
    assert response.status_code == 403


def test_job_listing_remains_public(client):
    response = client.get("/api/v1/jobs/")
    assert response.status_code == 200


def test_job_detail_remains_public(client):
    response = client.get("/api/v1/jobs/99999")
    assert response.status_code == 404
