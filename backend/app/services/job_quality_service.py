
import re
from urllib.parse import urlparse


def clean_text(value: str | None) -> str:
    """Convert HTML-like job descriptions into searchable text."""
    text = re.sub(r"<[^>]+>", " ", value or "")
    text = re.sub(r"\s+", " ", text)
    return text.lower().strip()


def evaluate_job_quality(candidate, job) -> dict:
    """
    Deterministic job eligibility and data-quality evaluation.

    This evaluator does not submit applications.
    """

    reasons = []
    warnings = []

    description = clean_text(job.description)
    title = clean_text(job.title)
    company = (job.company or "").strip()

    experience = candidate.experience_years or 0
    minimum = job.min_experience

    status = "ELIGIBLE"

    def reject(reason):
        nonlocal status
        status = "REJECTED"
        reasons.append(reason)

    def review(reason):
        nonlocal status
        if status != "REJECTED":
            status = "REVIEW_REQUIRED"
        warnings.append(reason)

    # 1. Essential job information
    if not company or company.lower() == "unknown":
        review("Company name is missing or unreliable.")

    if not job.title or job.title.lower() == "untitled":
        review("Job title is missing.")

    parsed_url = urlparse(job.job_url or "")

    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        reject("Job application URL is invalid.")

    # 2. Suspicious company metadata
    if company and " " not in company and "." in company:
        review("Company name looks like a website domain.")

    # 3. External job ID validation
    source_job_id = job.source_job_id or ""

    if not source_job_id.strip():
        review("External job ID is missing.")
    elif source_job_id.startswith(":"):
        review("External job ID appears malformed.")

    # 4. Experience eligibility
    fresher_phrases = [
        "freshers can apply",
        "freshers are welcome",
        "open to freshers",
        "fresh graduates can apply",
        "entry level",
        "entry-level",
        "0 years experience",
        "no experience required"
    ]

    fresher_allowed = any(
        phrase in description for phrase in fresher_phrases
    )

    fresher_restrictions = [
        "freshers cannot apply",
        "fresher cannot apply",
        "freshers can not apply",
        "fresher can not apply",
        "freshers are not eligible",
        "fresher is not eligible",
        "not for freshers",
        "fresh graduates are not eligible"
    ]

    fresher_rejected = any(
        phrase in description for phrase in fresher_restrictions
    )

    if fresher_rejected:
        reject("Job description explicitly excludes freshers.")

    elif minimum is not None and experience < minimum:

        if fresher_allowed:
            review(
                "Structured experience requirement conflicts "
                "with the description allowing freshers."
            )
        else:
            reject(
                f"Requires {minimum} years of experience; "
                f"candidate has {experience}."
            )

    # 5. Graduation year eligibility
    graduation_year = getattr(candidate, "graduation_year", None)

    if graduation_year:
        # Format 1: "2021 and 2022 graduates"
        years_before_cohort_keyword = re.findall(
            r"\b(20\d{2})\b"
            r"(?=[^.!?]{0,40}\b(?:graduates?|grads|batch|class)\b)",
            description
        )

        # Format 2: "Batch 2021", "Class of 2022",
        # or "Graduates of 2021"
        years_after_cohort_keyword = re.findall(
            r"\b(?:batch|class of|graduates? of)\s*(20\d{2})\b",
            description
        )

        mentioned_years = set(
            years_before_cohort_keyword + years_after_cohort_keyword
        )

        for year in mentioned_years:
            if int(year) != graduation_year:
                reject(
                    f"Job mentions graduation cohort {year}; "
                    f"candidate graduates in {graduation_year}."
                )
                break

    # 6. Remote-work consistency
    remote_text = f"{title} {description}"

    remote_indicators = [
        "remote",
        "work from home",
        "work-from-home",
        "fully distributed"
    ]

    mentions_remote = any(
        phrase in remote_text for phrase in remote_indicators
    )

    if mentions_remote and not job.is_remote:
        review(
            "Description or title mentions remote work, "
            "but structured remote status is false."
        )

    # 7. Missing structured information
    if not job.required_skills:
        review("Structured required skills are missing.")

    if minimum is None:
        review("Minimum experience requirement is unknown.")

    # 8. Final decision
    return {
        "job_id": job.id,
        "company": company,
        "title": job.title,
        "eligibility_status": status,
        "is_eligible_for_application": status == "ELIGIBLE",
        "rejection_reasons": reasons,
        "warnings": warnings
    }
