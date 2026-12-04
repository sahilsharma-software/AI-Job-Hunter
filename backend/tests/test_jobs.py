
# ==========================================
# AI JOB HUNTER - JOB API TEST SUITE
# ==========================================

# 1. CREATE JOB
def test_create_job(admin_client):
    payload = {
        "company": "Microsoft",
        "title": "Python Backend Developer",
        "location": "Bangalore",
        "description": "Backend testing job",
        "job_url": "https://example.com/create-test",
        "source": "pytest",
        "source_job_id": "create-001",
        "min_experience": 0,
        "max_experience": 1,
        "employment_type": "Full-time",
        "is_remote": False
    }

    response = admin_client.post("/api/v1/jobs/", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert data["company"] == "Microsoft"
    assert data["title"] == "Python Backend Developer"
    assert data["id"] is not None
    assert data["is_active"] is True


# 2. GET ALL JOBS
def test_get_all_jobs(admin_client):
    payload = {
        "company": "Google",
        "title": "Python Developer",
        "location": "Bangalore",
        "job_url": "https://example.com/google-test",
        "source": "pytest",
        "source_job_id": "google-001"
    }

    create_response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )
    assert create_response.status_code == 201

    response = admin_client.get("/api/v1/jobs/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["company"] == "Google"


# 3. GET SINGLE JOB
def test_get_single_job(admin_client):
    payload = {
        "company": "Microsoft",
        "title": "Backend Developer",
        "location": "Bangalore",
        "job_url": "https://example.com/single-test",
        "source": "pytest",
        "source_job_id": "single-001"
    }

    create_response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )

    assert create_response.status_code == 201

    job_id = create_response.json()["id"]

    response = admin_client.get(f"/api/v1/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json()["id"] == job_id
    assert response.json()["company"] == "Microsoft"


# 4. UPDATE JOB
def test_update_job(admin_client):
    payload = {
        "company": "Amazon",
        "title": "Python Developer",
        "location": "Hyderabad",
        "job_url": "https://example.com/update-test",
        "source": "pytest",
        "source_job_id": "update-001"
    }

    create_response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )

    assert create_response.status_code == 201

    job_id = create_response.json()["id"]

    updated_payload = {
        "company": "Amazon",
        "title": "Senior Python Backend Developer",
        "location": "Bangalore",
        "description": "Updated backend role",
        "job_url": "https://example.com/update-test",
        "source": "pytest",
        "source_job_id": "update-001",
        "min_experience": 0,
        "max_experience": 2,
        "employment_type": "Full-time",
        "is_remote": True
    }

    response = admin_client.put(
        f"/api/v1/jobs/{job_id}",
        json=updated_payload
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Senior Python Backend Developer"
    assert response.json()["location"] == "Bangalore"
    assert response.json()["is_remote"] is True


# 5. DELETE JOB
def test_delete_job(admin_client):
    payload = {
        "company": "Infosys",
        "title": "System Engineer",
        "location": "Pune",
        "job_url": "https://example.com/delete-test",
        "source": "pytest",
        "source_job_id": "delete-001"
    }

    create_response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )

    assert create_response.status_code == 201

    job_id = create_response.json()["id"]

    response = admin_client.delete(f"/api/v1/jobs/{job_id}")

    assert response.status_code == 204

    get_response = admin_client.get(f"/api/v1/jobs/{job_id}")

    assert get_response.status_code == 404


# 6. DUPLICATE JOB REJECTION
def test_duplicate_job_rejection(admin_client):
    payload = {
        "company": "Google",
        "title": "Backend Developer",
        "location": "Bangalore",
        "job_url": "https://example.com/duplicate-test",
        "source": "pytest",
        "source_job_id": "duplicate-001"
    }

    first_response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )

    second_response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


# 7. JOB NOT FOUND
def test_job_not_found(client):
    response = client.get("/api/v1/jobs/99999")

    assert response.status_code == 404


# 8. INVALID PAGINATION
def test_invalid_pagination(client):
    response = client.get(
        "/api/v1/jobs/?skip=-1&limit=500"
    )

    assert response.status_code == 422


# 9. INVALID JOB DATA
def test_invalid_job_data(admin_client):
    payload = {
        "company": "Google",
        "title": "Backend Developer",
        "job_url": "https://example.com/invalid-test"
    }

    response = admin_client.post(
        "/api/v1/jobs/",
        json=payload
    )

    assert response.status_code == 422


# ==========================================
# FILTERING TEST HELPER
# ==========================================

def create_filter_test_job(
    client,
    company,
    title,
    location,
    source_job_id,
    is_remote=False,
    employment_type="Full-time"
):
    payload = {
        "company": company,
        "title": title,
        "location": location,
        "description": "Filtering test job",
        "job_url": f"https://example.com/{source_job_id}",
        "source": "pytest",
        "source_job_id": source_job_id,
        "min_experience": 0,
        "max_experience": 1,
        "employment_type": employment_type,
        "is_remote": is_remote
    }

    response = client.post(
        "/api/v1/jobs/",
        json=payload
    )

    assert response.status_code == 201

    return response.json()


# ==========================================
# 10. COMPANY FILTER
# ==========================================

def test_filter_jobs_by_company(admin_client):

    create_filter_test_job(
        admin_client, "Microsoft", "Python Developer",
        "Bangalore", "filter-company-001"
    )

    create_filter_test_job(
        admin_client, "Google", "Backend Developer",
        "Hyderabad", "filter-company-002"
    )

    response = admin_client.get(
        "/api/v1/jobs/?company=micro"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["company"] == "Microsoft"


# ==========================================
# 11. JOB TITLE FILTER
# ==========================================

def test_filter_jobs_by_title(admin_client):

    create_filter_test_job(
        admin_client, "Microsoft", "Python Backend Developer",
        "Bangalore", "filter-title-001"
    )

    create_filter_test_job(
        admin_client, "Google", "Java Developer",
        "Hyderabad", "filter-title-002"
    )

    response = admin_client.get(
        "/api/v1/jobs/?title=python"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert "Python" in data[0]["title"]


# ==========================================
# 12. LOCATION FILTER
# ==========================================

def test_filter_jobs_by_location(admin_client):

    create_filter_test_job(
        admin_client, "Microsoft", "Python Developer",
        "Bangalore", "filter-location-001"
    )

    create_filter_test_job(
        admin_client, "Google", "Backend Developer",
        "Hyderabad", "filter-location-002"
    )

    response = admin_client.get(
        "/api/v1/jobs/?location=bangalore"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["location"] == "Bangalore"


# ==========================================
# 13. REMOTE JOB FILTER (TRUE)
# ==========================================

def test_filter_remote_jobs(admin_client):

    create_filter_test_job(
        admin_client, "Microsoft", "Python Developer",
        "Bangalore", "filter-remote-001",
        is_remote=True
    )

    create_filter_test_job(
        admin_client, "Google", "Backend Developer",
        "Hyderabad", "filter-remote-002",
        is_remote=False
    )

    response = admin_client.get(
        "/api/v1/jobs/?is_remote=true"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["is_remote"] is True


# ==========================================
# 14. NON-REMOTE JOB FILTER (FALSE)
# ==========================================

def test_filter_non_remote_jobs(admin_client):

    create_filter_test_job(
        admin_client, "Microsoft", "Python Developer",
        "Bangalore", "filter-nonremote-001",
        is_remote=False
    )

    create_filter_test_job(
        admin_client, "Google", "Backend Developer",
        "Hyderabad", "filter-nonremote-002",
        is_remote=True
    )

    response = admin_client.get(
        "/api/v1/jobs/?is_remote=false"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["is_remote"] is False


# ==========================================
# 15. COMBINED FILTER
# ==========================================

def test_combined_job_filters(admin_client):

    create_filter_test_job(
        admin_client,
        "Microsoft",
        "Python Backend Developer",
        "Bangalore",
        "filter-combined-001",
        is_remote=True,
        employment_type="Internship"
    )

    create_filter_test_job(
        admin_client,
        "Microsoft",
        "Python Backend Developer",
        "Hyderabad",
        "filter-combined-002",
        is_remote=True,
        employment_type="Internship"
    )

    create_filter_test_job(
        admin_client,
        "Google",
        "Python Backend Developer",
        "Bangalore",
        "filter-combined-003",
        is_remote=True,
        employment_type="Internship"
    )

    response = admin_client.get(
        "/api/v1/jobs/"
        "?company=Microsoft"
        "&title=Python"
        "&location=Bangalore"
        "&is_remote=true"
        "&employment_type=Internship"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1

    job = data[0]

    assert job["company"] == "Microsoft"
    assert job["location"] == "Bangalore"
    assert job["is_remote"] is True
    assert job["employment_type"] == "Internship"


# ==========================================
# CANDIDATE API TESTS
# PRESERVED FROM ORIGINAL FILE
# ==========================================

def register_and_login(client, email="candidate-owner@example.com"):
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


def candidate_payload(email="candidate@example.com"):
    return {
        "full_name": "Test Candidate",
        "email": email,
        "phone": "9876543210",
        "education": "B.Tech Computer Science",
        "university": "Test University",
        "graduation_year": 2027,
        "cgpa": "8.48",
        "skills": ["Python", "C++", "FastAPI", "PostgreSQL"],
        "experience_years": 0,
        "preferred_roles": [
            "Python Backend Developer",
            "AI Engineer"
        ],
        "preferred_locations": ["Bangalore", "Mohali"],
    }


def create_authenticated_candidate(client, headers, email="candidate@example.com"):
    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(email),
        headers=headers,
    )

    assert response.status_code == 201

    return response.json()


def test_create_candidate(client):
    headers = register_and_login(client)

    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(),
        headers=headers,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["full_name"] == "Test Candidate"
    assert data["email"] == "candidate@example.com"
    assert data["graduation_year"] == 2027
    assert data["experience_years"] == 0
    assert data["id"] is not None


def test_get_candidate(client):
    headers = register_and_login(client)

    candidate = create_authenticated_candidate(client, headers)
    candidate_id = candidate["id"]

    response = client.get(
        f"/api/v1/candidates/{candidate_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == candidate_id


def test_update_candidate(client):
    headers = register_and_login(client)

    candidate = create_authenticated_candidate(client, headers)
    candidate_id = candidate["id"]

    updated_payload = candidate_payload()
    updated_payload["skills"] = [
        "Python", "FastAPI", "Docker", "PostgreSQL"
    ]
    updated_payload["preferred_locations"] = [
        "Bangalore", "Pune"
    ]

    response = client.put(
        f"/api/v1/candidates/{candidate_id}",
        json=updated_payload,
        headers=headers,
    )

    assert response.status_code == 200
    assert "Docker" in response.json()["skills"]
    assert "Pune" in response.json()["preferred_locations"]


def test_duplicate_candidate_email(client):
    first_headers = register_and_login(
        client,
        "first-owner@example.com",
    )

    second_headers = register_and_login(
        client,
        "second-owner@example.com",
    )

    first_response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload("shared@example.com"),
        headers=first_headers,
    )

    second_response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload("shared@example.com"),
        headers=second_headers,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_user_cannot_create_multiple_candidate_profiles(client):
    headers = register_and_login(client)

    first_response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload("first@example.com"),
        headers=headers,
    )

    second_response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload("second@example.com"),
        headers=headers,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_invalid_candidate_email(client):
    headers = register_and_login(client)

    payload = candidate_payload(email="not-an-email")

    response = client.post(
        "/api/v1/candidates/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422


def test_candidate_not_found(client):
    headers = register_and_login(client)

    response = client.get(
        "/api/v1/candidates/99999",
        headers=headers,
    )

    assert response.status_code == 404


def test_invalid_graduation_year(client):
    headers = register_and_login(client)

    payload = candidate_payload()
    payload["graduation_year"] = 2045

    response = client.post(
        "/api/v1/candidates/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422


def test_candidate_creation_requires_authentication(client):
    response = client.post(
        "/api/v1/candidates/",
        json=candidate_payload(),
    )

    assert response.status_code == 401


def test_candidate_retrieval_requires_authentication(client):
    headers = register_and_login(client)
    candidate = create_authenticated_candidate(client, headers)

    response = client.get(
        f"/api/v1/candidates/{candidate['id']}",
    )

    assert response.status_code == 401


def test_user_cannot_access_another_users_candidate(client):
    first_headers = register_and_login(
        client,
        "owner-one@example.com",
    )

    second_headers = register_and_login(
        client,
        "owner-two@example.com",
    )

    candidate = create_authenticated_candidate(
        client,
        first_headers,
        "owner-one-candidate@example.com",
    )

    response = client.get(
        f"/api/v1/candidates/{candidate['id']}",
        headers=second_headers,
    )

    assert response.status_code == 404


def test_user_cannot_update_another_users_candidate(client):
    first_headers = register_and_login(
        client,
        "owner-three@example.com",
    )

    second_headers = register_and_login(
        client,
        "owner-four@example.com",
    )

    candidate = create_authenticated_candidate(
        client,
        first_headers,
        "owner-three-candidate@example.com",
    )

    response = client.put(
        f"/api/v1/candidates/{candidate['id']}",
        json=candidate_payload("owner-four-candidate@example.com"),
        headers=second_headers,
    )

    assert response.status_code == 404


def test_candidate_creation_cannot_inject_resume_paths(client):
    headers = register_and_login(client)

    payload = candidate_payload()
    payload["backend_resume_path"] = "../../sensitive/file.pdf"
    payload["ai_resume_path"] = "../../sensitive/ai.pdf"

    response = client.post(
        "/api/v1/candidates/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["backend_resume_path"] is None
    assert data["ai_resume_path"] is None


def test_candidate_update_cannot_inject_resume_paths(client):
    headers = register_and_login(client)

    candidate = create_authenticated_candidate(client, headers)

    payload = candidate_payload()
    payload["backend_resume_path"] = "../../sensitive/file.pdf"
    payload["ai_resume_path"] = "../../sensitive/ai.pdf"

    response = client.put(
        f"/api/v1/candidates/{candidate['id']}",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["backend_resume_path"] is None
    assert data["ai_resume_path"] is None
