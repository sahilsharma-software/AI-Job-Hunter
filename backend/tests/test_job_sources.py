
import pytest

from app.integrations.job_sources.base import BaseJobSource
from app.integrations.job_sources.manual_source import ManualJobSource
from app.services.job_discovery_service import JobDiscoveryService


def test_manual_source_returns_jobs():
    source = ManualJobSource()

    jobs = source.fetch_jobs()

    assert len(jobs) == 2
    assert jobs[0]["company"] == "Microsoft"
    assert jobs[1]["company"] == "Google"


def test_manual_source_job_structure():
    source = ManualJobSource()

    jobs = source.fetch_jobs()

    required_fields = {
        "company",
        "title",
        "location",
        "description",
        "job_url",
        "source",
        "source_job_id",
        "required_skills"
    }

    for job in jobs:
        assert required_fields.issubset(job.keys())


def test_manual_source_query_filter():
    source = ManualJobSource()

    jobs = source.fetch_jobs(query="Python")

    assert len(jobs) == 2


def test_manual_source_returns_empty_for_unknown_query():
    source = ManualJobSource()

    jobs = source.fetch_jobs(query="Blockchain")

    assert jobs == []


def test_discovery_service_collects_jobs():
    source = ManualJobSource()
    service = JobDiscoveryService(sources=[source])

    jobs = service.discover_jobs()

    assert len(jobs) == 2


def test_discovery_service_filters_by_query():
    source = ManualJobSource()
    service = JobDiscoveryService(sources=[source])

    jobs = service.discover_jobs(query="Microsoft")

    assert len(jobs) == 1
    assert jobs[0]["company"] == "Microsoft"


def test_discovery_service_handles_source_failure():
    class FailingSource(BaseJobSource):
        def fetch_jobs(self, query=None):
            raise RuntimeError("Provider unavailable")

    service = JobDiscoveryService(
        sources=[
            FailingSource(),
            ManualJobSource()
        ]
    )

    jobs = service.discover_jobs()

    assert len(jobs) == 2


def test_discovery_service_with_no_sources():
    service = JobDiscoveryService(sources=[])

    jobs = service.discover_jobs()

    assert jobs == []
