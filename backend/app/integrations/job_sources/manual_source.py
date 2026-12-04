
from app.integrations.job_sources.base import BaseJobSource


class ManualJobSource(BaseJobSource):
    """
    Manual job source for development and testing.
    """

    def fetch_jobs(self, query: str | None = None) -> list[dict]:

        jobs = [
            {
                "company": "Microsoft",
                "title": "Python Backend Developer",
                "location": "Bangalore",
                "description": (
                    "Python backend development using "
                    "FastAPI, PostgreSQL and SQLAlchemy."
                ),
                "job_url": "https://example.com/microsoft-backend",
                "source": "manual",
                "source_job_id": "manual-ms-001",
                "min_experience": 0,
                "max_experience": 2,
                "employment_type": "Full-time",
                "is_remote": False,
                "required_skills": [
                    "Python",
                    "FastAPI",
                    "PostgreSQL",
                    "SQLAlchemy"
                ]
            },
            {
                "company": "Google",
                "title": "Junior Software Engineer",
                "location": "Hyderabad",
                "description": (
                    "Software engineering role involving "
                    "Python, C++ and problem solving."
                ),
                "job_url": "https://example.com/google-swe",
                "source": "manual",
                "source_job_id": "manual-google-001",
                "min_experience": 0,
                "max_experience": 1,
                "employment_type": "Full-time",
                "is_remote": False,
                "required_skills": [
                    "Python",
                    "C++"
                ]
            }
        ]

        if not query:
            return jobs

        query = query.lower()

        return [
            job for job in jobs
            if query in job["title"].lower()
            or query in job["description"].lower()
            or query in job["company"].lower()
        ]
