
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


def test_unauthenticated_user_cannot_run_job_discovery(client):
    response = client.post("/api/v1/job-discovery/run")

    assert response.status_code == 401


def test_normal_user_cannot_run_job_discovery(client):
    headers = register_and_login(
        client,
        "normal-discovery@example.com",
    )

    response = client.post(
        "/api/v1/job-discovery/run",
        headers=headers,
    )

    assert response.status_code == 403


def test_admin_can_run_job_discovery(admin_client, monkeypatch):
    from app.api.v1 import job_discovery

    class FakePipeline:
        def __init__(self, db, sources):
            self.db = db
            self.sources = sources

        def run_pipeline(self, query=None):
            return {
                "query": query,
                "discovered_count": 2,
                "ingestion": {
                    "total_received": 2,
                    "inserted": 2,
                    "duplicates": 0,
                    "failed": 0,
                },
            }

    monkeypatch.setattr(
        job_discovery,
        "JobPipelineService",
        FakePipeline,
    )

    response = admin_client.post(
        "/api/v1/job-discovery/run",
        params={"query": "Python Backend"},
    )

    assert response.status_code == 200
    assert response.json()["query"] == "Python Backend"
    assert response.json()["discovered_count"] == 2
    assert response.json()["ingestion"]["inserted"] == 2
