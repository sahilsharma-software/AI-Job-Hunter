
from app.integrations.job_sources.base import BaseJobSource


class JobDiscoveryService:
    """
    Coordinates multiple job sources and collects job listings.
    """

    def __init__(self, sources: list[BaseJobSource]):
        self.sources = sources

    def discover_jobs(
        self,
        query: str | None = None
    ) -> list[dict]:

        discovered_jobs = []

        for source in self.sources:
            try:
                jobs = source.fetch_jobs(query=query)

                if jobs:
                    discovered_jobs.extend(jobs)

            except Exception as error:
                print(
                    f"Job source failed: "
                    f"{source.__class__.__name__}: {error}"
                )

        return discovered_jobs
