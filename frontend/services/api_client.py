
import httpx


BASE_URL = "http://127.0.0.1:8000/api/v1"


class APIError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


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
                error_data = response.json()
                detail = error_data.get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text

            raise APIError(
                message=f"{response.status_code}: {detail}",
                status_code=response.status_code,
            )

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


# RESUME MANAGEMENT

def upload_candidate_resume(token, candidate_id, resume_type, uploaded_file):
    return request(
        "POST",
        f"/resumes/{candidate_id}/{resume_type}",
        token=token,
        files={
            "file": (
                uploaded_file.name,
                uploaded_file.getvalue(),
                uploaded_file.type or "application/pdf",
            )
        },
    )


def get_resume_recommendation(token, candidate_id, job_id):
    return request(
        "GET",
        f"/resume-selection/{candidate_id}/{job_id}",
        token=token,
    )


# RESUME LIBRARY

def get_resume_library(token, candidate_id, include_archived=False):
    return request(
        "GET",
        f"/resumes/library/{candidate_id}",
        token=token,
        params={"include_archived": include_archived},
    )


def create_library_resume(
    token,
    candidate_id,
    name,
    category,
    uploaded_file,
):
    return request(
        "POST",
        f"/resumes/library/{candidate_id}",
        token=token,
        data={
            "name": name,
            "category": category,
        },
        files={
            "file": (
                uploaded_file.name,
                uploaded_file.getvalue(),
                uploaded_file.type or "application/pdf",
            )
        },
    )


def update_library_resume(
    token,
    candidate_id,
    resume_id,
    update_data,
):
    return request(
        "PATCH",
        f"/resumes/library/{candidate_id}/{resume_id}",
        token=token,
        json=update_data,
    )


def get_resume_versions(token, candidate_id, resume_id):
    return request(
        "GET",
        f"/resumes/library/{candidate_id}/{resume_id}/versions",
        token=token,
    )


def add_resume_version(
    token,
    candidate_id,
    resume_id,
    uploaded_file,
):
    return request(
        "POST",
        f"/resumes/library/{candidate_id}/{resume_id}/versions",
        token=token,
        files={
            "file": (
                uploaded_file.name,
                uploaded_file.getvalue(),
                uploaded_file.type or "application/pdf",
            )
        },
    )


# APPLICATION RESUME UPDATE

def update_application_resume(
    token,
    application_id,
    resume_version_id,
):
    return request(
        "PATCH",
        f"/applications/{application_id}/resume",
        token=token,
        json={
            "resume_version_id": resume_version_id,
        },
    )
