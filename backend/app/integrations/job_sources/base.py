
from abc import ABC, abstractmethod


class BaseJobSource(ABC):
    """
    Common interface for all job discovery providers.
    Every job source must implement fetch_jobs().
    """

    @abstractmethod
    def fetch_jobs(self, query: str | None = None) -> list[dict]:
        """
        Fetch jobs from a particular source.

        Args:
            query: Optional job search keyword.

        Returns:
            A list of normalized job dictionaries.
        """
        raise NotImplementedError
