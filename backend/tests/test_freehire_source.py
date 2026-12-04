import httpx
import pytest

from app.integrations.job_sources.freehire_source import FreeHireJobSource


def sample_job():
    return {
        "external_id": "job-123",
        "source": "naukri",
        "company": "Example Technologies",
        "title": "Python Backend Developer",
        "location": "Bangalore",
        "description": "<p>Python and FastAPI developer</p>",
        "apply_url": "https://example.com/apply/123",
        "url": "",
        "work_mode": "remote",
        "skills": ["Python", "FastAPI", "PostgreSQL"],
        "enrichment": {
            "experience_years_min": 1,
            "employment_type": "full_time",
        },
    }


class MockResponse:

    def __init__(self, data, status_error=None, json_error=None):
        self.data = data
        self.status_error = status_error
        self.json_error = json_error

    def json(self):
        if self.json_error:
            raise self.json_error

        return self.data

    def raise_for_status(self):
        if self.status_error:
            raise self.status_error


def install_mock_response(monkeypatch, response, captured=None):

    def mock_get(url, params, timeout):
        if captured is not None:
            captured["url"] = url
            captured["params"] = params
            captured["timeout"] = timeout

        return response

    monkeypatch.setattr(
        "app.integrations.job_sources.freehire_source.httpx.get",
        mock_get,
    )


def test_fetch_jobs_normalizes_api_response(monkeypatch):

    captured = {}

    install_mock_response(
        monkeypatch,
        MockResponse({"data": [sample_job()]}),
        captured,
    )

    source = FreeHireJobSource(country="IN", limit=10)

    jobs = source.fetch_jobs("Python Backend")

    assert len(jobs) == 1

    job = jobs[0]

    assert job["company"] == "Example Technologies"
    assert job["title"] == "Python Backend Developer"
    assert job["source"] == "freehire:naukri"
    assert job["source_job_id"] == "job-123"
    assert job["is_remote"] is True
    assert job["min_experience"] == 1
    assert job["required_skills"] == [
        "Python",
        "FastAPI",
        "PostgreSQL",
    ]

    assert captured["url"] == FreeHireJobSource.BASE_URL
    assert captured["params"]["q"] == "Python Backend"
    assert captured["params"]["countries"] == "IN"
    assert captured["params"]["limit"] == 10


def test_fetch_jobs_uses_original_url_as_fallback(monkeypatch):

    job_data = sample_job()
    job_data["apply_url"] = ""
    job_data["url"] = "https://company.com/careers/job-123"

    install_mock_response(
        monkeypatch,
        MockResponse({"data": [job_data]}),
    )

    jobs = FreeHireJobSource().fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0]["job_url"] == (
        "https://company.com/careers/job-123"
    )


def test_fetch_jobs_skips_missing_application_url(monkeypatch):

    job_data = sample_job()
    job_data["apply_url"] = ""
    job_data["url"] = ""

    install_mock_response(
        monkeypatch,
        MockResponse({"data": [job_data]}),
    )

    assert FreeHireJobSource().fetch_jobs() == []


def test_fetch_jobs_handles_http_failure(monkeypatch):

    request = httpx.Request(
        "GET",
        FreeHireJobSource.BASE_URL,
    )

    response = httpx.Response(
        500,
        request=request,
    )

    error = httpx.HTTPStatusError(
        "Server error",
        request=request,
        response=response,
    )

    install_mock_response(
        monkeypatch,
        MockResponse({}, status_error=error),
    )

    with pytest.raises(httpx.HTTPStatusError):
        FreeHireJobSource().fetch_jobs()


def test_fetch_jobs_returns_empty_list(monkeypatch):

    install_mock_response(
        monkeypatch,
        MockResponse({"data": []}),
    )

    assert FreeHireJobSource().fetch_jobs() == []


def test_fetch_jobs_handles_non_dictionary_payload(monkeypatch):

    install_mock_response(
        monkeypatch,
        MockResponse(["invalid"]),
    )

    assert FreeHireJobSource().fetch_jobs() == []


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"data": None},
        {"data": "invalid"},
        {"data": {"job": "invalid"}},
    ],
)
def test_fetch_jobs_handles_invalid_data_collection(
    monkeypatch,
    payload,
):

    install_mock_response(
        monkeypatch,
        MockResponse(payload),
    )

    assert FreeHireJobSource().fetch_jobs() == []


def test_fetch_jobs_handles_invalid_json(monkeypatch):

    install_mock_response(
        monkeypatch,
        MockResponse(
            None,
            json_error=ValueError("Invalid JSON"),
        ),
    )

    assert FreeHireJobSource().fetch_jobs() == []


def test_fetch_jobs_skips_invalid_records_but_keeps_valid_ones(
    monkeypatch,
):

    valid_job = sample_job()

    invalid_job = sample_job()
    invalid_job["external_id"] = None

    install_mock_response(
        monkeypatch,
        MockResponse({
            "data": [
                None,
                "invalid",
                invalid_job,
                valid_job,
            ]
        }),
    )

    jobs = FreeHireJobSource().fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0]["source_job_id"] == "job-123"


@pytest.mark.parametrize(
    "invalid_url",
    [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "http://localhost/jobs",
        "http://127.0.0.1/jobs",
        "http://192.168.1.10/jobs",
        "https://company.internal/jobs",
        "https://user:password@example.com/jobs",
        "https://example.com:8080/jobs",
        "not-a-url",
        "",
    ],
)
def test_fetch_jobs_skips_invalid_urls(monkeypatch, invalid_url):

    job_data = sample_job()
    job_data["apply_url"] = invalid_url
    job_data["url"] = ""

    install_mock_response(
        monkeypatch,
        MockResponse({"data": [job_data]}),
    )

    assert FreeHireJobSource().fetch_jobs() == []


def test_fetch_jobs_handles_incorrect_nested_data_types(monkeypatch):

    job_data = sample_job()

    job_data["skills"] = "Python"
    job_data["enrichment"] = "invalid"
    job_data["work_mode"] = ["remote"]
    job_data["location"] = 123
    job_data["description"] = None

    install_mock_response(
        monkeypatch,
        MockResponse({"data": [job_data]}),
    )

    jobs = FreeHireJobSource().fetch_jobs()

    assert len(jobs) == 1

    job = jobs[0]

    assert job["required_skills"] == []
    assert job["min_experience"] is None
    assert job["employment_type"] is None
    assert job["is_remote"] is False
    assert job["location"] is None
    assert job["description"] is None


def test_fetch_jobs_filters_invalid_skills_and_duplicates(monkeypatch):

    job_data = sample_job()

    job_data["skills"] = [
        "Python",
        "",
        None,
        "FastAPI",
        "Python",
        123,
    ]

    install_mock_response(
        monkeypatch,
        MockResponse({"data": [job_data]}),
    )

    jobs = FreeHireJobSource().fetch_jobs()

    assert jobs[0]["required_skills"] == [
        "Python",
        "FastAPI",
    ]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"country": ""},
        {"country": None},
        {"limit": 0},
        {"limit": 101},
        {"limit": True},
        {"timeout": 0},
        {"timeout": -1},
    ],
)
def test_constructor_rejects_invalid_configuration(kwargs):

    with pytest.raises(ValueError):
        FreeHireJobSource(**kwargs)


def test_fetch_jobs_uses_default_query_for_blank_query(monkeypatch):

    captured = {}

    install_mock_response(
        monkeypatch,
        MockResponse({"data": []}),
        captured,
    )

    FreeHireJobSource().fetch_jobs("   ")

    assert captured["params"]["q"] == "Python Backend Developer"