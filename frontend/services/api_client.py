
import httpx


BASE_URL = "http://127.0.0.1:8000/api/v1"


class APIError(Exception):
    pass


def request(method, endpoint, token=None, **kwargs):
    headers = kwargs.pop("headers", {}).copy()

    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = httpx.request(
            method,
            f"{BASE_URL}{endpoint}",
            headers=headers,
            timeout=30.0,
            **kwargs,
        )

        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text

            raise APIError(f"{response.status_code}: {detail}")

        if response.status_code == 204:
            return None

        if not response.content:
            return None

        return response.json()

    except httpx.RequestError as exc:
        raise APIError(
            "Backend se connection nahi ho pa raha. "
            "Check karo FastAPI server running hai ya nahi."
        ) from exc


# AUTHENTICATION

def register(email, password):
    return request(
        "POST",
        "/auth/register",
        json={
            "email": email,
            "password": password,
        },
    )


def login(email, password):
    return request(
        "POST",
        "/auth/login",
        data={
            "username": email,
            "password": password,
        },
    )


def get_current_user(token):
    return request(
        "GET",
        "/auth/me",
        token=token,
    )


# CANDIDATE

def get_my_candidate(token):
    return request(
        "GET",
        "/candidates/me",
        token=token,
    )


def create_candidate(token, candidate_data):
    return request(
        "POST",
        "/candidates/",
        token=token,
        json=candidate_data,
    )


def update_candidate(token, candidate_id, candidate_data):
    return request(
        "PUT",
        f"/candidates/{candidate_id}",
        token=token,
        json=candidate_data,
    )


# JOBS

def get_jobs(token=None, **filters):
    return request(
        "GET",
        "/jobs/",
        token=token,
        params=filters,
    )


def get_job(token, job_id):
    return request(
        "GET",
        f"/jobs/{job_id}",
        token=token,
    )


# JOB MATCHING

def get_matching(token, candidate_id):
    return request(
        "GET",
        f"/matching/{candidate_id}",
        token=token,
    )


# AGENT SETTINGS

def get_agent_settings(token, candidate_id):
    return request(
        "GET",
        f"/agent-settings/{candidate_id}",
        token=token,
    )


def create_agent_settings(token, settings_data):
    return request(
        "POST",
        "/agent-settings/",
        token=token,
        json=settings_data,
    )


def update_agent_settings(token, candidate_id, settings_data):
    return request(
        "PUT",
        f"/agent-settings/{candidate_id}",
        token=token,
        json=settings_data,
    )


# APPLICATIONS

def get_applications(token, candidate_id):
    return request(
        "GET",
        f"/applications/candidate/{candidate_id}",
        token=token,
    )


def create_application(token, application_data):
    return request(
        "POST",
        "/applications",
        token=token,
        json=application_data,
    )


def update_application_status(token, application_id, status, notes=None):
    return request(
        "PATCH",
        f"/applications/{application_id}/status",
        token=token,
        json={
            "status": status,
            "notes": notes,
        },
    )


def approve_application(token, application_id):
    return request(
        "POST",
        f"/applications/{application_id}/approve",
        token=token,
    )


def reject_application(token, application_id):
    return request(
        "POST",
        f"/applications/{application_id}/reject",
        token=token,
    )


def get_application_history(token, application_id):
    return request(
        "GET",
        f"/applications/{application_id}/history",
        token=token,
    )
