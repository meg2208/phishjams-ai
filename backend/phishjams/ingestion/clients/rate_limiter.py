"""Rate-limited HTTP client with token bucket, exponential backoff, and circuit breaker."""

import asyncio
import logging
import random
import time

import httpx

logger = logging.getLogger(__name__)


class TokenBucket:
    """Async token bucket rate limiter."""

    def __init__(self, rate: float) -> None:
        self.rate = rate  # tokens per second
        self.max_tokens = rate  # burst size = 1 second worth
        self.tokens = rate
        self.last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait until a token is available."""
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(self.max_tokens, self.tokens + elapsed * self.rate)
            self.last_refill = now

            if self.tokens < 1:
                wait = (1 - self.tokens) / self.rate
                await asyncio.sleep(wait)
                self.tokens = 0
                self.last_refill = time.monotonic()
            else:
                self.tokens -= 1


class CircuitOpenError(Exception):
    """Raised when the circuit breaker is open."""


class CircuitBreaker:
    """Circuit breaker that opens after consecutive failures."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        window: float = 60.0,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.window = window
        self.failures: list[float] = []
        self.state = "closed"  # closed, open, half_open
        self.opened_at: float = 0

    def record_success(self) -> None:
        """Record a successful request."""
        self.failures.clear()
        self.state = "closed"

    def record_failure(self) -> None:
        """Record a failed request."""
        now = time.monotonic()
        self.failures = [t for t in self.failures if now - t < self.window]
        self.failures.append(now)

        if len(self.failures) >= self.failure_threshold:
            self.state = "open"
            self.opened_at = now
            logger.warning("Circuit breaker OPEN after %d failures", len(self.failures))

    def check(self) -> None:
        """Check if requests are allowed. Raises CircuitOpenError if not."""
        if self.state == "closed":
            return
        if self.state == "open":
            if time.monotonic() - self.opened_at >= self.recovery_timeout:
                self.state = "half_open"
                logger.info("Circuit breaker HALF-OPEN, allowing probe request")
                return
            raise CircuitOpenError("Circuit breaker is open")


class RetryableError(Exception):
    """Raised for HTTP errors that should trigger a retry."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Retryable HTTP error: {status_code}")


class RateLimitedClient:
    """HTTP client with rate limiting, retries, and circuit breaker."""

    def __init__(
        self,
        rate: float = 3.0,
        max_retries: int = 5,
        base_delay: float = 2.0,
        max_delay: float = 120.0,
    ) -> None:
        self.bucket = TokenBucket(rate)
        self.breaker = CircuitBreaker()
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def get(self, url: str, **kwargs: object) -> httpx.Response:
        """Make a rate-limited GET request with retries and circuit breaking."""
        for attempt in range(self.max_retries + 1):
            self.breaker.check()
            await self.bucket.acquire()

            try:
                client = await self._get_client()
                response = await client.get(url, **kwargs)  # type: ignore[arg-type]

                if response.status_code in (429, 500, 502, 503, 504):
                    raise RetryableError(response.status_code)

                self.breaker.record_success()
                return response

            except (RetryableError, httpx.RequestError) as e:
                self.breaker.record_failure()

                if attempt == self.max_retries:
                    logger.error("Max retries reached for %s: %s", url, e)
                    raise

                delay = min(self.base_delay * (2**attempt), self.max_delay)
                jitter = random.uniform(0, 0.5 * delay)
                total_delay = delay + jitter
                logger.warning(
                    "Retry %d/%d for %s (%.1fs delay): %s",
                    attempt + 1,
                    self.max_retries,
                    url,
                    total_delay,
                    e,
                )
                await asyncio.sleep(total_delay)

        # Should never reach here, but satisfy type checker
        msg = "Exhausted retries"
        raise RuntimeError(msg)

    async def get_json(self, url: str, **kwargs: object) -> dict:
        """GET request that returns parsed JSON."""
        response = await self.get(url, **kwargs)
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
