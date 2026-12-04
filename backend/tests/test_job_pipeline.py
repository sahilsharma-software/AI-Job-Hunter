
from app.models.job import Job
from app.integrations.job_sources.manual_source import ManualJobSource
from app.services.job_pipeline_service import JobPipelineService


def test_pipeline_discovers_and_saves_jobs(db_session):
    service = JobPipelineService(
        db=db_session,
        sources=[ManualJobSource()]
    )

    result = service.run_pipeline()

    assert result["discovered_count"] == 2
    assert result["ingestion"]["inserted"] == 2
    assert result["ingestion"]["duplicates"] == 0
    assert result["ingestion"]["failed"] == 0

    assert db_session.query(Job).count() == 2


def test_pipeline_does_not_insert_duplicates(db_session):
    service = JobPipelineService(
        db=db_session,
        sources=[ManualJobSource()]
    )

    first_result = service.run_pipeline()
    second_result = service.run_pipeline()

    assert first_result["ingestion"]["inserted"] == 2
    assert second_result["ingestion"]["inserted"] == 0
    assert second_result["ingestion"]["duplicates"] == 2

    assert db_session.query(Job).count() == 2


def test_pipeline_supports_query_filter(db_session):
    service = JobPipelineService(
        db=db_session,
        sources=[ManualJobSource()]
    )

    result = service.run_pipeline(query="Microsoft")

    assert result["discovered_count"] == 1
    assert result["ingestion"]["inserted"] == 1

    saved_jobs = db_session.query(Job).all()

    assert len(saved_jobs) == 1
    assert saved_jobs[0].company == "Microsoft"


def test_pipeline_handles_no_matching_jobs(db_session):
    service = JobPipelineService(
        db=db_session,
        sources=[ManualJobSource()]
    )

    result = service.run_pipeline(query="Blockchain")

    assert result["discovered_count"] == 0
    assert result["ingestion"]["inserted"] == 0
    assert db_session.query(Job).count() == 0
