"""Phish.net API v5 client."""

import logging

from phishjams.config import settings
from phishjams.ingestion.clients.rate_limiter import RateLimitedClient

logger = logging.getLogger(__name__)

BASE_URL = "https://api.phish.net/v5"


class PhishNetClient:
    """Client for the Phish.net API v5."""

    def __init__(self) -> None:
        self.api_key = settings.phishnet_api_key
        self.client = RateLimitedClient(rate=settings.phishnet_rate_limit)

    def _url(self, path: str) -> str:
        return f"{BASE_URL}/{path}.json?apikey={self.api_key}"

    async def get_venues(self) -> list[dict]:
        """Fetch all venues."""
        data = await self.client.get_json(self._url("venues"))
        return data.get("data", [])

    async def get_songs(self) -> list[dict]:
        """Fetch all songs."""
        data = await self.client.get_json(self._url("songs"))
        return data.get("data", [])

    async def get_shows_by_year(self, year: int) -> list[dict]:
        """Fetch all shows for a given year."""
        data = await self.client.get_json(self._url(f"shows/showyear/{year}"))
        return data.get("data", [])

    async def get_setlist(self, show_date: str) -> list[dict]:
        """Fetch setlist for a specific show date (YYYY-MM-DD)."""
        data = await self.client.get_json(self._url(f"setlists/showdate/{show_date}"))
        return data.get("data", [])

    async def get_jamcharts(self) -> list[dict]:
        """Fetch all jam chart entries (bulk)."""
        data = await self.client.get_json(self._url("jamcharts"))
        return data.get("data", [])

    async def get_reviews(self, show_id: int) -> list[dict]:
        """Fetch reviews for a specific show."""
        data = await self.client.get_json(self._url(f"reviews/showid/{show_id}"))
        return data.get("data", [])

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self.client.close()
