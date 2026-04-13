"""Phish.in API v2 client."""

import logging

from phishjams.config import settings
from phishjams.ingestion.clients.rate_limiter import RateLimitedClient

logger = logging.getLogger(__name__)

BASE_URL = "https://phish.in/api/v2"


class PhishInClient:
    """Client for the Phish.in API v2."""

    def __init__(self) -> None:
        self.client = RateLimitedClient(rate=settings.phishin_rate_limit)

    async def get_tags(self) -> list[dict]:
        """Fetch the full Tagin' Project tag vocabulary."""
        data = await self.client.get_json(
            f"{BASE_URL}/tags",
            headers={"Accept": "application/json"},
        )
        # Response is a list directly, or may be nested
        if isinstance(data, list):
            return data
        return data.get("data", data.get("tags", []))

    async def get_show(self, show_date: str) -> dict | None:
        """Fetch a show by date (YYYY-MM-DD). Returns None if not found."""
        try:
            response = await self.client.get(
                f"{BASE_URL}/shows/{show_date}",
                headers={"Accept": "application/json"},
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except Exception:
            logger.warning("Failed to fetch Phish.in show for %s", show_date)
            return None

    async def get_shows_page(self, page: int = 1, per_page: int = 50) -> dict:
        """Fetch a page of shows."""
        data = await self.client.get_json(
            f"{BASE_URL}/shows?page={page}&per_page={per_page}&sort_attr=date&sort_dir=asc",
            headers={"Accept": "application/json"},
        )
        return data

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self.client.close()
