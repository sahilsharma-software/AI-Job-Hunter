import ipaddress
from urllib.parse import urlsplit

import httpx

from app.integrations.job_sources.base import BaseJobSource


class FreeHireJobSource(BaseJobSource):
    """
    Fetches public job listings from the FreeHire API
    and normalizes valid records.
    """

    BASE_URL = "https://freehire.me/api/v1/jobs/search"

    BLOCKED_HOST_SUFFIXES = (
        ".localhost",
        ".local",
        ".internal",
        ".lan",
    )

    def __init__(
        self,
        country: str = "IN",
        limit: int = 20,
        timeout: float = 20.0,
    ):
        if not isinstance(country, str) or not country.strip():
            raise ValueError("Country must be a non-empty string")

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
            or limit > 100
        ):
            raise ValueError("Limit must be between 1 and 100")

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout <= 0
        ):
            raise ValueError("Timeout must be positive")

        self.country = country.strip().upper()
        self.limit = limit
        self.timeout = float(timeout)

    @classmethod
    def _is_valid_job_url(cls, url: object) -> bool:
        """
        Perform syntactic URL validation before storing a job URL.

        Full DNS/public-IP validation remains the responsibility
        of BrowserManager immediately before navigation.
        """
        if not isinstance(url, str) or not url:
            return False

        if url != url.strip():
            return False

        if "\\" in url:
            return False

        if any(
            character.isspace() or ord(character) < 32
            for character in url
        ):
            return False

        try:
            parsed = urlsplit(url)

            if parsed.scheme.lower() not in {"http", "https"}:
                return False

            if not parsed.netloc or not parsed.hostname:
                return False

            if parsed.username is not None or parsed.password is not None:
                return False

            port = parsed.port

            expected_port = (
                80 if parsed.scheme.lower() == "http" else 443
            )

            if port is not None and port != expected_port:
                return False

            hostname = parsed.hostname.rstrip(".").lower()

            if not hostname or hostname == "localhost":
                return False

            if any(
                hostname.endswith(suffix)
                for suffix in cls.BLOCKED_HOST_SUFFIXES
            ):
                return False

            try:
                ip = ipaddress.ip_address(hostname)

                if not ip.is_global:
                    return False

            except ValueError:
                pass

            return True

        except (ValueError, UnicodeError):
            return False

    @staticmethod
    def _clean_text(value: object) -> str | None:
        if not isinstance(value, str):
            return None

        value = value.strip()

        return value or None

    @staticmethod
    def _clean_experience(value: object) -> int | float | None:
        if isinstance(value, bool):
            return None

        if not isinstance(value, (int, float)):
            return None

        if value < 0:
            return None

        return value

    @staticmethod
    def _clean_skills(value: object) -> list[str]:
        if not isinstance(value, list):
            return []

        cleaned = []

        for skill in value:
            if isinstance(skill, str) and skill.strip():
                cleaned.append(skill.strip())

        return list(dict.fromkeys(cleaned))

    @classmethod
    def _normalize_job(cls, item: object) -> dict | None:
        if not isinstance(item, dict):
            return None

        external_id = item.get("external_id")
        original_source = cls._clean_text(item.get("source"))

        if (
            isinstance(external_id, bool)
            or not isinstance(external_id, (str, int))
        ):
            return None

        external_id = str(external_id).strip()

        if not external_id or not original_source:
            return None

        apply_url = cls._clean_text(item.get("apply_url"))
        original_url = cls._clean_text(item.get("url"))

        job_url = apply_url or original_url

        if not cls._is_valid_job_url(job_url):
            return None

        company = cls._clean_text(item.get("company")) or "Unknown"
        title = cls._clean_text(item.get("title")) or "Untitled"

        enrichment = item.get("enrichment")

        if not isinstance(enrichment, dict):
            enrichment = {}

        work_mode = cls._clean_text(item.get("work_mode"))

        return {
            "company": company,
            "title": title,
            "location": cls._clean_text(item.get("location")),
            "description": cls._clean_text(item.get("description")),
            "job_url": job_url,
            "source": f"freehire:{original_source}",
            "source_job_id": external_id,
            "min_experience": cls._clean_experience(
                enrichment.get("experience_years_min")
            ),
            "max_experience": None,
            "employment_type": cls._clean_text(
                enrichment.get("employment_type")
            ),
            "is_remote": (
                work_mode.lower() == "remote"
                if work_mode
                else False
            ),
            "required_skills": cls._clean_skills(
                item.get("skills")
            ),
        }

    def fetch_jobs(
        self,
        query: str | None = None,
    ) -> list[dict]:

        search_query = (
            query.strip()
            if isinstance(query, str) and query.strip()
            else "Python Backend Developer"
        )

        params = {
            "q": search_query,
            "countries": self.country,
            "limit": self.limit,
        }

        response = httpx.get(
            self.BASE_URL,
            params=params,
            timeout=self.timeout,
        )

        response.raise_for_status()

        try:
            payload = response.json()
        except (ValueError, TypeError):
            return []

        if not isinstance(payload, dict):
            return []

        raw_jobs = payload.get("data")

        if not isinstance(raw_jobs, list):
            return []

        normalized_jobs = []

        for item in raw_jobs:
            normalized_job = self._normalize_job(item)

            if normalized_job is not None:
                normalized_jobs.append(normalized_job)

        return normalized_jobs