
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.job import Job


ALLOWED_JOB_FIELDS = {
    "company",
    "title",
    "location",
    "description",
    "job_url",
    "source",
    "source_job_id",
    "min_experience",
    "max_experience",
    "employment_type",
    "is_remote",
    "is_active",
    "required_skills",
}

REQUIRED_JOB_FIELDS = {
    "company",
    "title",
    "job_url",
    "source",
    "source_job_id",
}


def _is_valid_job_data(job_data: dict) -> bool:
    if not isinstance(job_data, dict):
        return False

    for field in REQUIRED_JOB_FIELDS:
        value = job_data.get(field)

        if not isinstance(value, str) or not value.strip():
            return False

    return True


def _is_duplicate(db: Session, job_data: dict) -> bool:
    return (
        db.query(Job)
        .filter(
            or_(
                (
                    (Job.source == job_data["source"])
                    & (
                        Job.source_job_id
                        == job_data["source_job_id"]
                    )
                ),
                Job.job_url == job_data["job_url"],
            )
        )
        .first()
        is not None
    )


def ingest_discovered_jobs(
    db: Session,
    discovered_jobs: list[dict],
) -> dict:
    inserted_count = 0
    duplicate_count = 0
    failed_count = 0

    for job_data in discovered_jobs:

        if not _is_valid_job_data(job_data):
            failed_count += 1
            continue

        safe_job_data = {
            key: value
            for key, value in job_data.items()
            if key in ALLOWED_JOB_FIELDS
        }

        if _is_duplicate(db, safe_job_data):
            duplicate_count += 1
            continue

        try:
            new_job = Job(**safe_job_data)

            db.add(new_job)
            db.commit()

            inserted_count += 1

        except IntegrityError:
            db.rollback()

            if _is_duplicate(db, safe_job_data):
                duplicate_count += 1
            else:
                failed_count += 1

        except Exception:
            db.rollback()
            failed_count += 1

    return {
        "total_received": len(discovered_jobs),
        "inserted": inserted_count,
        "duplicates": duplicate_count,
        "failed": failed_count,
    }
