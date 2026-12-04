
from app.models.user import User
from app.core.security import verify_password


REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"

TEST_EMAIL = "auth-test@example.com"
TEST_PASSWORD = "StrongPassword123!"


def register_user(client, email=TEST_EMAIL, password=TEST_PASSWORD):
    return client.post(
        REGISTER_URL,
        json={
            "email": email,
            "password": password,
        },
    )


def login_user(client, email=TEST_EMAIL, password=TEST_PASSWORD):
    return client.post(
        LOGIN_URL,
        data={
            "username": email,
            "password": password,
        },
    )


def test_register_user_success(client, db_session):
    response = register_user(client)

    assert response.status_code == 201

    data = response.json()

    assert data["email"] == TEST_EMAIL
    assert data["is_active"] is True
    assert "id" in data
    assert "created_at" in data
    assert "hashed_password" not in data
    assert "password" not in data

    user = db_session.query(User).filter(
        User.email == TEST_EMAIL
    ).first()

    assert user is not None
    assert user.hashed_password != TEST_PASSWORD
    assert verify_password(TEST_PASSWORD, user.hashed_password)


def test_register_duplicate_email_returns_conflict(client):
    first_response = register_user(client)
    second_response = register_user(client)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_register_short_password_returns_validation_error(client):
    response = register_user(
        client,
        password="short",
    )

    assert response.status_code == 422


def test_login_success(client):
    register_response = register_user(client)

    assert register_response.status_code == 201

    response = login_user(client)

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


def test_login_wrong_password_returns_unauthorized(client):
    register_response = register_user(client)

    assert register_response.status_code == 201

    response = login_user(
        client,
        password="WrongPassword123!",
    )

    assert response.status_code == 401


def test_login_nonexistent_user_returns_unauthorized(client):
    response = login_user(
        client,
        email="unknown@example.com",
    )

    assert response.status_code == 401


def test_authenticated_user_can_access_me(client):
    register_response = register_user(client)

    assert register_response.status_code == 201

    login_response = login_user(client)

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    response = client.get(
        ME_URL,
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 200
    assert response.json()["email"] == TEST_EMAIL
    assert response.json()["is_active"] is True


def test_me_without_token_returns_unauthorized(client):
    response = client.get(ME_URL)

    assert response.status_code == 401


def test_me_with_invalid_token_returns_unauthorized(client):
    response = client.get(
        ME_URL,
        headers={
            "Authorization": "Bearer invalid.token.value",
        },
    )

    assert response.status_code == 401


def test_inactive_user_cannot_login(client, db_session):
    register_response = register_user(client)

    assert register_response.status_code == 201

    user = db_session.query(User).filter(
        User.email == TEST_EMAIL
    ).first()

    assert user is not None

    user.is_active = False
    db_session.commit()

    response = login_user(client)

    assert response.status_code == 401
