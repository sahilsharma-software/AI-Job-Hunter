
import re
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.candidate import Candidate
from app.models.agent_settings import AgentSettings

from app.services.job_quality_service import evaluate_job_quality


def normalize_text(value: str) -> str:
    return re.sub(
        r"[^a-z0-9+#.]",
        " ",
        (value or "").lower()
    ).strip()


def normalize_company(value: str) -> str:
    normalized = normalize_text(value)

    suffixes = {
        "inc", "incorporated", "llc", "ltd",
        "limited", "private", "pvt", "corporation", "corp"
    }

    words = [
        word for word in normalized.split()
        if word not in suffixes
    ]

    return " ".join(words)


def normalize_title(value: str) -> str:
    return normalize_text(value)


def normalize_location(value: str | None) -> str:
    return normalize_text(value or "")


def find_possible_duplicate_groups(jobs):
    """
    Identify possible duplicate listings without deleting or merging jobs.

    A group is formed only when company, normalized title and location
    all match. Missing locations are not treated as equivalent.
    """

    groups = defaultdict(list)

    for job in jobs:
        company = normalize_company(job.company or "")
        title = normalize_title(job.title or "")
        location = normalize_location(job.location)

        if not company or not title or not location:
            continue

        key = (company, title, location)
        groups[key].append(job.id)

    duplicate_ids_by_job = {}

    for job_ids in groups.values():
        if len(job_ids) < 2:
            continue

        sorted_ids = sorted(job_ids)

        for job_id in sorted_ids:
            duplicate_ids_by_job[job_id] = [
                other_id
                for other_id in sorted_ids
                if other_id != job_id
            ]

    return duplicate_ids_by_job


def is_job_source_allowed(job_source, allowed_sources):
    source = (job_source or "").strip().lower()

    allowed = {
        str(item).strip().lower()
        for item in (allowed_sources or [])
        if str(item).strip()
    }

    if not source or not allowed:
        return False

    if source in allowed:
        return True

    if ":" in source:
        source_family = source.split(":", 1)[0].strip()
        return source_family in allowed

    return False


def calculate_skill_match(candidate, job):
    candidate_skills = candidate.skills or []
    required_skills = getattr(job, "required_skills", None) or []

    if required_skills:
        normalized_candidate_skills = {
            normalize_text(skill)
            for skill in candidate_skills
            if normalize_text(skill)
        }

        matched_skills = []
        missing_skills = []

        for skill in required_skills:
            normalized_skill = normalize_text(skill)

            if normalized_skill in normalized_candidate_skills:
                matched_skills.append(skill)
            else:
                missing_skills.append(skill)

        score = (
            len(matched_skills) / len(required_skills)
        ) * 40

        return round(score, 2), matched_skills, missing_skills

    job_text = normalize_text(
        f"{job.title or ''} {job.description or ''}"
    )

    matched_skills = []
    missing_skills = []

    for skill in candidate_skills:
        normalized_skill = normalize_text(skill)

        if normalized_skill and re.search(
            rf"(?<![a-z0-9]){re.escape(normalized_skill)}(?![a-z0-9])",
            job_text
        ):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    if not candidate_skills:
        return 0.0, matched_skills, missing_skills

    score = (
        len(matched_skills) / len(candidate_skills)
    ) * 40

    return round(score, 2), matched_skills, missing_skills


def calculate_role_match(candidate, job):
    preferred_roles = candidate.preferred_roles or []

    if not preferred_roles:
        return 0.0

    job_title = normalize_text(job.title or "")
    job_words = set(job_title.split())

    generic_role_words = {
        "engineer",
        "developer",
        "specialist",
        "professional",
        "associate",
        "staff",
        "senior",
        "junior",
        "lead",
        "principal",
        "manager",
    }

    best_score = 0.0

    for role in preferred_roles:
        normalized_role = normalize_text(role)

        if not normalized_role:
            continue

        if normalized_role == job_title:
            return 30.0

        role_words = {
            word
            for word in normalized_role.split()
            if word not in generic_role_words
        }

        if not role_words:
            continue

        meaningful_overlap = len(role_words & job_words)

        score = (
            meaningful_overlap / len(role_words)
        ) * 30

        best_score = max(best_score, score)

    return round(best_score, 2)


def calculate_experience_match(candidate, job):
    experience = candidate.experience_years or 0

    minimum = job.min_experience
    maximum = job.max_experience

    if minimum is not None and experience < minimum:
        return 0.0

    if maximum is not None and experience > maximum:
        return 0.0

    return 20.0


def calculate_location_match(candidate, job):
    preferred_locations = candidate.preferred_locations or []

    if job.is_remote:
        return 10.0

    if not preferred_locations or not job.location:
        return 0.0

    job_location = normalize_text(job.location)

    for location in preferred_locations:
        normalized_location = normalize_text(location)

        if normalized_location and normalized_location in job_location:
            return 10.0

    return 0.0


def calculate_job_match(candidate, job):
    skill_score, matched_skills, missing_skills = (
        calculate_skill_match(candidate, job)
    )

    role_score = calculate_role_match(candidate, job)
    experience_score = calculate_experience_match(candidate, job)
    location_score = calculate_location_match(candidate, job)

    total_score = round(
        skill_score
        + role_score
        + experience_score
        + location_score,
        2
    )

    experience = candidate.experience_years or 0

    minimum = job.min_experience
    maximum = job.max_experience

    meets_experience_requirement = (
        (minimum is None or experience >= minimum)
        and
        (maximum is None or experience <= maximum)
    )

    return {
        "match_score": total_score,
        "meets_experience_requirement": meets_experience_requirement,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "score_breakdown": {
            "skills": skill_score,
            "role": role_score,
            "experience": experience_score,
            "location": location_score,
        }
    }


def validate_application_eligibility(
    db: Session,
    candidate_id: int,
    job_id: int,
):
    """
    Re-evaluate application eligibility using current database data.

    Raises ValueError with a specific reason when the application
    must not proceed to approval.
    """

    candidate = db.query(Candidate).filter(
        Candidate.id == candidate_id
    ).first()

    if not candidate:
        raise ValueError("Candidate not found")

    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise ValueError("Job not found")

    if not job.is_active:
        raise ValueError("Cannot approve an application for an inactive job")

    settings = db.query(AgentSettings).filter(
        AgentSettings.candidate_id == candidate_id
    ).first()

    if not settings:
        raise ValueError("Agent settings not found")

    quality_result = evaluate_job_quality(candidate, job)

    if quality_result["eligibility_status"] != "ELIGIBLE":
        raise ValueError(
            "Job quality check failed: "
            + "; ".join(
                quality_result["rejection_reasons"]
                + quality_result["warnings"]
            )
        )

    source_allowed = is_job_source_allowed(
        job.source,
        settings.allowed_job_sources,
    )

    if not source_allowed:
        raise ValueError(
            f"Job source '{job.source}' is not approved"
        )

    match_result = calculate_job_match(candidate, job)

    if not match_result["meets_experience_requirement"]:
        raise ValueError(
            "Candidate does not meet the job experience requirement"
        )

    if match_result["match_score"] < settings.minimum_match_score:
        raise ValueError(
            "Job match score is below the candidate's minimum match score"
        )

    return {
        "candidate_id": candidate_id,
        "job_id": job_id,
        "match_score": match_result["match_score"],
        "eligibility_status": quality_result["eligibility_status"],
        "source_allowed": source_allowed,
        "is_eligible_for_application": True,
    }


def get_candidate_job_matches(
    db: Session,
    candidate_id: int
):
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id)
        .first()
    )

    if not candidate:
        return None, "Candidate not found"

    settings = (
        db.query(AgentSettings)
        .filter(AgentSettings.candidate_id == candidate_id)
        .first()
    )

    if not settings:
        return None, "Agent settings not found"

    jobs = (
        db.query(Job)
        .filter(Job.is_active.is_(True))
        .all()
    )

    duplicate_ids_by_job = find_possible_duplicate_groups(jobs)

    matched_jobs = []

    quality_counts = {
        "ELIGIBLE": 0,
        "REVIEW_REQUIRED": 0,
        "REJECTED": 0,
    }

    allowed_sources = settings.allowed_job_sources or []

    for job in jobs:
        quality_result = evaluate_job_quality(candidate, job)
        quality_status = quality_result["eligibility_status"]

        quality_counts[quality_status] += 1

        match_result = calculate_job_match(candidate, job)

        source_allowed = is_job_source_allowed(
            job.source,
            allowed_sources
        )

        warnings = list(quality_result["warnings"])
        rejection_reasons = list(
            quality_result["rejection_reasons"]
        )

        meets_minimum_match_score = (
            match_result["match_score"] >= settings.minimum_match_score
        )

        if not meets_minimum_match_score:
            warnings.append(
                f"Match score ({match_result['match_score']}%) is below "
                f"your minimum required score ({settings.minimum_match_score}%)."
            )

        if not source_allowed:
            warnings.append(
                f"Job source '{job.source}' is not approved "
                "in the candidate's allowed job sources."
            )

        if not match_result["meets_experience_requirement"]:
            rejection_reasons.append(
                "Candidate does not meet the job experience requirement."
            )

        duplicate_job_ids = duplicate_ids_by_job.get(job.id, [])
        possible_duplicate = bool(duplicate_job_ids)

        if possible_duplicate:
            warnings.append(
                "Possible duplicate listing. Compare the original posting "
                f"with job ID(s): {', '.join(map(str, duplicate_job_ids))}. "
                "This listing has not been removed or merged."
            )

        application_eligible = (
            quality_result["is_eligible_for_application"]
            and source_allowed
            and match_result["meets_experience_requirement"]
            and meets_minimum_match_score
        )

        effective_status = quality_status

        if (
            quality_status == "ELIGIBLE"
            and not match_result["meets_experience_requirement"]
        ):
            effective_status = "REJECTED"
        elif (
            quality_status == "ELIGIBLE"
            and not meets_minimum_match_score
        ):
            effective_status = "REVIEW_REQUIRED"

        matched_jobs.append({
            "job_id": job.id,
            "company": job.company,
            "title": job.title,
            "location": job.location,
            "job_url": job.job_url,
            "source": job.source,
            "source_allowed": source_allowed,

            **match_result,

            "eligibility_status": effective_status,
            "is_eligible_for_application": application_eligible,

            "rejection_reasons": rejection_reasons,
            "warnings": warnings,

            "possible_duplicate": possible_duplicate,
            "duplicate_job_ids": duplicate_job_ids,
        })

    matched_jobs.sort(
        key=lambda item: item["match_score"],
        reverse=True
    )

    return {
        "candidate_id": candidate_id,
        "total_jobs_evaluated": len(jobs),
        "quality_summary": quality_counts,
        "matched_jobs": matched_jobs,
    }, None
