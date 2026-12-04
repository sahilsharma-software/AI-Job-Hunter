
from types import SimpleNamespace

import pytest

from app.services.job_quality_service import evaluate_job_quality


@pytest.fixture
def candidate():
    return SimpleNamespace(
        experience_years=0,
        graduation_year=2027
    )


def make_job(**overrides):
    data = {
        "id": 1,
        "company": "Example Technologies",
        "title": "Python Backend Developer",
        "description": "Python, FastAPI and PostgreSQL developer.",
        "job_url": "https://example.com/jobs/123",
        "source_job_id": "job-123",
        "min_experience": None,
        "is_remote": False,
        "required_skills": ["Python", "FastAPI"]
    }

    data.update(overrides)

    return SimpleNamespace(**data)


def test_job_with_missing_experience_is_reviewed(candidate):

    job = make_job()

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REVIEW_REQUIRED"
    assert result["is_eligible_for_application"] is False


def test_job_requiring_five_years_is_rejected(candidate):

    job = make_job(min_experience=5)

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REJECTED"
    assert any(
        "Requires 5 years" in reason
        for reason in result["rejection_reasons"]
    )


def test_job_explicitly_rejecting_freshers_is_rejected(candidate):

    job = make_job(
        description="Freshers cannot apply. Requires experienced developers."
    )

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REJECTED"


def test_conflicting_fresher_information_requires_review(candidate):

    job = make_job(
        min_experience=2,
        description="Freshers can apply for this Python developer role."
    )

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REVIEW_REQUIRED"


def test_invalid_job_url_is_rejected(candidate):

    job = make_job(job_url="not-a-valid-url")

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REJECTED"


def test_domain_as_company_name_requires_review(candidate):

    job = make_job(company="careers.example.com")

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REVIEW_REQUIRED"


def test_remote_mismatch_requires_review(candidate):

    job = make_job(
        title="Python Backend Engineer Remote",
        is_remote=False
    )

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REVIEW_REQUIRED"


def test_old_graduation_batch_is_rejected(candidate):

    job = make_job(
        description="Only 2021 and 2022 graduates can apply."
    )

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REJECTED"


def test_valid_job_is_eligible(candidate):

    job = make_job(
        min_experience=0,
        description="Python Backend Developer. "
                    "Freshers can apply. "
                    "Experience: 0 years.",
        required_skills=["Python", "FastAPI"]
    )

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "ELIGIBLE"
    assert result["is_eligible_for_application"] is True


def test_missing_skills_requires_review(candidate):

    job = make_job(required_skills=[])

    result = evaluate_job_quality(candidate, job)

    assert result["eligibility_status"] == "REVIEW_REQUIRED"
