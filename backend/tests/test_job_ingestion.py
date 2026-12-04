
from sqlalchemy.exc import IntegrityError

from app.models.job import Job
from app.services.job_ingestion_service import ingest_discovered_jobs


def sample_job():
    return {
        "company": "Microsoft",
        "title": "Python Backend Developer",
        "location": "Bangalore",
        "description": "Python and FastAPI development",
        "job_url": "https://example.com/jobs/ms-001",
        "source": "manual",
        "source_job_id": "ms-001",
        "min_experience": 0,
        "max_experience": 2,
        "employment_type": "Full-time",
        "is_remote": False,
        "required_skills": ["Python", "FastAPI"],
    }


def test_ingestion_inserts_new_job(db_session):
    result = ingest_discovered_jobs(
        db_session,
        [sample_job()],
    )

    assert result["inserted"] == 1
    assert result["duplicates"] == 0
    assert result["failed"] == 0
    assert db_session.query(Job).count() == 1


def test_ingestion_skips_duplicate_external_id(db_session):
    job = sample_job()

    first_result = ingest_discovered_jobs(
        db_session,
        [job],
    )

    second_result = ingest_discovered_jobs(
        db_session,
        [job],
    )

    assert first_result["inserted"] == 1
    assert second_result["inserted"] == 0
    assert second_result["duplicates"] == 1
    assert db_session.query(Job).count() == 1


def test_ingestion_handles_duplicate_job_url(db_session):
    first_job = sample_job()
    second_job = sample_job()

    second_job["source_job_id"] = "different-id"

    result = ingest_discovered_jobs(
        db_session,
        [first_job, second_job],
    )

    assert result["inserted"] == 1
    assert result["duplicates"] == 1
    assert result["failed"] == 0
    assert db_session.query(Job).count() == 1


def test_ingestion_rejects_missing_external_identity(db_session):
    job = sample_job()
    job["source_job_id"] = None

    result = ingest_discovered_jobs(
        db_session,
        [job],
    )

    assert result["inserted"] == 0
    assert result["failed"] == 1
    assert db_session.query(Job).count() == 0


def test_ingestion_rejects_missing_required_company(db_session):
    job = sample_job()
    job["company"] = ""

    result = ingest_discovered_jobs(
        db_session,
        [job],
    )

    assert result["inserted"] == 0
    assert result["failed"] == 1
    assert db_session.query(Job).count() == 0


def test_ingestion_ignores_unapproved_model_fields(db_session):
    job = sample_job()
    job["id"] = 999
    job["is_admin"] = True

    result = ingest_discovered_jobs(
        db_session,
        [job],
    )

    inserted_job = db_session.query(Job).first()

    assert result["inserted"] == 1
    assert inserted_job.id != 999
    assert not hasattr(inserted_job, "is_admin")


def test_ingestion_classifies_non_duplicate_integrity_error_as_failed(
    db_session,
    monkeypatch,
):
    job = sample_job()

    def raise_integrity_error():
        raise IntegrityError(
            "INSERT",
            {},
            Exception("Simulated database constraint failure"),
        )

    monkeypatch.setattr(
        db_session,
        "commit",
        raise_integrity_error,
    )

    result = ingest_discovered_jobs(
        db_session,
        [job],
    )

    assert result["inserted"] == 0
    assert result["duplicates"] == 0
    assert result["failed"] == 1


def test_ingestion_handles_empty_list(db_session):
    result = ingest_discovered_jobs(
        db_session,
        [],
    )

    assert result == {
        "total_received": 0,
        "inserted": 0,
        "duplicates": 0,
        "failed": 0,
    }
