
from types import SimpleNamespace

from app.services.matching_service import (
    calculate_job_match,
    get_candidate_job_matches,
    is_job_source_allowed,
)

from app.models.candidate import Candidate
from app.models.job import Job
from app.models.agent_settings import AgentSettings


# -----------------------------------------
# TEST HELPERS
# -----------------------------------------

def create_candidate(**overrides):
    data = {
        "skills": ["Python", "FastAPI"],
        "preferred_roles": ["Python Backend Developer"],
        "experience_years": 0,
        "preferred_locations": ["Bangalore"],
        "graduation_year": 2027
    }

    data.update(overrides)

    return SimpleNamespace(**data)


def create_job(**overrides):
    data = {
        "id": 1,
        "company": "Example Technologies",
        "title": "Python Backend Developer",
        "description": "Required skills: Python and FastAPI",
        "job_url": "https://example.com/jobs/123",
        "source": "manual",
        "source_job_id": "test-job-123",
        "min_experience": 0,
        "max_experience": 2,
        "location": "Bangalore",
        "is_remote": False,
        "required_skills": ["Python", "FastAPI"]
    }

    data.update(overrides)

    return SimpleNamespace(**data)


# -----------------------------------------
# BASIC MATCHING TESTS
# -----------------------------------------

def test_perfect_job_match():
    candidate = create_candidate()
    job = create_job()

    result = calculate_job_match(candidate, job)

    assert result["match_score"] == 100.0
    assert result["meets_experience_requirement"] is True
    assert result["matched_skills"] == ["Python", "FastAPI"]
    assert result["missing_skills"] == []


def test_experience_requirement_not_met():
    candidate = create_candidate(experience_years=0)
    job = create_job(min_experience=3)

    result = calculate_job_match(candidate, job)

    assert result["meets_experience_requirement"] is False
    assert result["score_breakdown"]["experience"] == 0.0


def test_remote_job_matches_location():
    candidate = create_candidate(
        preferred_locations=["Bangalore"]
    )

    job = create_job(
        location="New Delhi",
        is_remote=True
    )

    result = calculate_job_match(candidate, job)

    assert result["score_breakdown"]["location"] == 10.0


def test_no_candidate_skills():
    candidate = create_candidate(skills=[])
    job = create_job()

    result = calculate_job_match(candidate, job)

    assert result["score_breakdown"]["skills"] == 0.0
    assert result["matched_skills"] == []


def test_no_preferred_roles():
    candidate = create_candidate(preferred_roles=[])
    job = create_job()

    result = calculate_job_match(candidate, job)

    assert result["score_breakdown"]["role"] == 0.0


def test_match_score_never_exceeds_100():
    candidate = create_candidate()
    job = create_job()

    result = calculate_job_match(candidate, job)

    assert 0 <= result["match_score"] <= 100


# -----------------------------------------
# DATABASE MATCHING TESTS
# -----------------------------------------

def test_get_candidate_job_matches(client, db_session):
    candidate = Candidate(
        full_name="Test Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"]
    )

    db_session.add(settings)

    job = Job(
        company="Microsoft",
        title="Python Backend Developer",
        location="Bangalore",
        description="Required skills: Python and FastAPI",
        job_url="https://example.com/test-job",
        source="manual",
        source_job_id="test-match-001",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"]
    )

    db_session.add(job)
    db_session.commit()

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert error is None
    assert result["candidate_id"] == candidate.id
    assert result["total_jobs_evaluated"] == 1
    assert len(result["matched_jobs"]) == 1
    assert result["matched_jobs"][0]["company"] == "Microsoft"


def test_matching_candidate_not_found(db_session):
    result, error = get_candidate_job_matches(
        db_session,
        99999
    )

    assert result is None
    assert error == "Candidate not found"


def test_matching_settings_not_found(db_session):
    candidate = Candidate(
        full_name="Test Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert result is None
    assert error == "Agent settings not found"


# -----------------------------------------
# JOB-SPECIFIC SKILL MATCHING
# -----------------------------------------

def test_job_specific_required_skills():
    candidate = create_candidate(
        skills=["Python", "FastAPI", "C++", "Docker"]
    )

    job = create_job(
        required_skills=[
            "Python",
            "FastAPI",
            "PostgreSQL",
            "SQLAlchemy"
        ]
    )

    result = calculate_job_match(candidate, job)

    assert result["score_breakdown"]["skills"] == 20.0

    assert result["matched_skills"] == [
        "Python",
        "FastAPI"
    ]

    assert result["missing_skills"] == [
        "PostgreSQL",
        "SQLAlchemy"
    ]


# -----------------------------------------
# ROLE MATCHING TESTS
# -----------------------------------------

def test_unrelated_role_gets_zero_score():
    candidate = create_candidate(
        preferred_roles=["Python Backend Developer"]
    )

    job = create_job(title="Graphic Designer")

    result = calculate_job_match(candidate, job)

    assert result["score_breakdown"]["role"] == 0.0


def test_generic_word_overlap_does_not_get_role_score():
    candidate = create_candidate(
        preferred_roles=["Software Engineer"]
    )

    job = create_job(title="Mechanical Engineer")

    result = calculate_job_match(candidate, job)

    assert result["score_breakdown"]["role"] == 0.0


def test_similar_role_gets_partial_score():
    candidate = create_candidate(
        preferred_roles=["Python Backend Developer"]
    )

    job = create_job(title="Python API Developer")

    result = calculate_job_match(candidate, job)

    assert 0.0 < result["score_breakdown"]["role"] < 30.0


# -----------------------------------------
# JOB QUALITY INTEGRATION TESTS
# -----------------------------------------

def test_eligible_job_appears_in_matching_results(
    client,
    db_session
):
    candidate = Candidate(
        full_name="Eligible Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"]
    )

    db_session.add(settings)

    job = Job(
        company="Example Technologies",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python Backend Developer. Freshers can apply.",
        job_url="https://example.com/eligible-job",
        source="manual",
        source_job_id="eligible-job-001",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"]
    )

    db_session.add(job)
    db_session.commit()

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert error is None
    assert len(result["matched_jobs"]) == 1

    matched_job = result["matched_jobs"][0]

    assert matched_job["eligibility_status"] == "ELIGIBLE"
    assert matched_job["source_allowed"] is True
    assert matched_job["is_eligible_for_application"] is True
    assert matched_job["rejection_reasons"] == []


def test_below_minimum_match_score_job_remains_visible_but_not_eligible(
    client,
    db_session
):
    candidate = Candidate(
        full_name="Below Threshold Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )
    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)
    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"]
    )
    db_session.add(settings)
    job = Job(
        company="Threshold Test Technologies",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python Backend Developer. Freshers can apply.",
        job_url="https://example.com/below-threshold-job",
        source="manual",
        source_job_id="below-threshold-001",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "PostgreSQL", "Docker", "AWS"]
    )
    db_session.add(job)
    db_session.commit()
    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )
    assert error is None
    assert len(result["matched_jobs"]) == 1
    matched_job = result["matched_jobs"][0]
    assert matched_job["match_score"] < 75
    assert matched_job["eligibility_status"] == "REVIEW_REQUIRED"
    assert matched_job["source_allowed"] is True
    assert matched_job["is_eligible_for_application"] is False
    assert any(
        "minimum required score" in warning.lower()
        for warning in matched_job["warnings"]
    )
def test_review_required_job_appears_in_matching_results(
    client,
    db_session
):
    candidate = Candidate(
        full_name="Review Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"]
    )

    db_session.add(settings)

    job = Job(
        company="Example Technologies",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python Backend Developer. FastAPI required.",
        job_url="https://example.com/review-job",
        source="manual",
        source_job_id="review-job-001",
        min_experience=None,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"]
    )

    db_session.add(job)
    db_session.commit()

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert error is None
    assert len(result["matched_jobs"]) == 1

    matched_job = result["matched_jobs"][0]

    assert matched_job["eligibility_status"] == "REVIEW_REQUIRED"
    assert matched_job["source_allowed"] is True
    assert matched_job["is_eligible_for_application"] is False
    assert len(matched_job["warnings"]) > 0


def test_rejected_job_appears_in_matching_results(
    client,
    db_session
):
    candidate = Candidate(
        full_name="Rejected Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"]
    )

    db_session.add(settings)

    job = Job(
        company="Example Technologies",
        title="Python Backend Developer",
        location="Bangalore",
        description="Freshers cannot apply. Experienced developers only.",
        job_url="https://example.com/rejected-job",
        source="manual",
        source_job_id="rejected-job-001",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"]
    )

    db_session.add(job)
    db_session.commit()

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert error is None
    assert len(result["matched_jobs"]) == 1

    matched_job = result["matched_jobs"][0]

    assert matched_job["eligibility_status"] == "REJECTED"
    assert matched_job["source_allowed"] is True
    assert matched_job["is_eligible_for_application"] is False
    assert len(matched_job["rejection_reasons"]) > 0


# -----------------------------------------
# SOURCE AUTHORIZATION TESTS
# -----------------------------------------

def test_manual_source_is_allowed():
    assert is_job_source_allowed(
        "manual",
        ["manual"]
    ) is True


def test_freehire_provider_is_allowed():
    assert is_job_source_allowed(
        "freehire:greenhouse",
        ["freehire"]
    ) is True


def test_unapproved_provider_is_not_allowed():
    assert is_job_source_allowed(
        "greenhouse",
        ["freehire"]
    ) is False


def test_empty_allowlist_rejects_all_sources():
    assert is_job_source_allowed(
        "manual",
        []
    ) is False


def test_unapproved_source_cannot_be_application_eligible(
    db_session
):
    candidate = Candidate(
        full_name="Source Test Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["manual"]
    )

    db_session.add(settings)

    job = Job(
        company="Example Technologies",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python Backend Developer. Freshers can apply.",
        job_url="https://example.com/unapproved-source",
        source="freehire:greenhouse",
        source_job_id="source-test-001",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"]
    )

    db_session.add(job)
    db_session.commit()

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert error is None
    assert len(result["matched_jobs"]) == 1

    matched_job = result["matched_jobs"][0]

    assert matched_job["match_score"] == 100.0
    assert matched_job["source_allowed"] is False
    assert matched_job["eligibility_status"] == "ELIGIBLE"
    assert matched_job["is_eligible_for_application"] is False
    assert len(matched_job["warnings"]) > 0


def test_approved_freehire_provider_is_application_eligible(
    db_session
):
    candidate = Candidate(
        full_name="FreeHire Test Candidate",
        education="B.Tech",
        graduation_year=2027,
        skills=["Python", "FastAPI"],
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore"],
        experience_years=0
    )

    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    settings = AgentSettings(
        candidate_id=candidate.id,
        daily_application_limit=10,
        minimum_match_score=75,
        allowed_job_sources=["freehire"]
    )

    db_session.add(settings)

    job = Job(
        company="Example Technologies",
        title="Python Backend Developer",
        location="Bangalore",
        description="Python Backend Developer. Freshers can apply.",
        job_url="https://example.com/approved-freehire",
        source="freehire:greenhouse",
        source_job_id="source-test-002",
        min_experience=0,
        max_experience=2,
        is_active=True,
        required_skills=["Python", "FastAPI"]
    )

    db_session.add(job)
    db_session.commit()

    result, error = get_candidate_job_matches(
        db_session,
        candidate.id
    )

    assert error is None
    assert len(result["matched_jobs"]) == 1

    matched_job = result["matched_jobs"][0]

    assert matched_job["match_score"] == 100.0
    assert matched_job["source_allowed"] is True
    assert matched_job["eligibility_status"] == "ELIGIBLE"
    assert matched_job["is_eligible_for_application"] is True


def test_maximum_experience_requirement_is_enforced():
    candidate = create_candidate(experience_years=5)
    job = create_job(max_experience=2)

    result = calculate_job_match(candidate, job)

    assert result["meets_experience_requirement"] is False
    assert result["score_breakdown"]["experience"] == 0.0
