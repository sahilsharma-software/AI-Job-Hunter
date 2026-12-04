
from sqlalchemy.orm import Session

from app.integrations.job_sources.base import BaseJobSource
from app.services.job_discovery_service import JobDiscoveryService
from app.services.job_ingestion_service import ingest_discovered_jobs


class JobPipelineService:
    """
    Coordinates the complete job discovery and ingestion pipeline.
    """

    def __init__(
        self,
        db: Session,
        sources: list[BaseJobSource]
    ):
        self.db = db
        self.discovery_service = JobDiscoveryService(
            sources=sources
        )

    def run_pipeline(
        self,
        query: str | None = None
    ) -> dict:
        # Step 1: Discover jobs from configured sources.
        discovered_jobs = self.discovery_service.discover_jobs(
            query=query
        )

        # Step 2: Persist discovered jobs safely.
        ingestion_result = ingest_discovered_jobs(
            self.db,
            discovered_jobs
        )

        # Step 3: Return a combined pipeline summary.
        return {
            "query": query,
            "discovered_count": len(discovered_jobs),
            "ingestion": ingestion_result
        }
