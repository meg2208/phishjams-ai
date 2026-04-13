"""Tests for rate limiting components."""

import time

import pytest

from phishjams.ingestion.clients.rate_limiter import (
    CircuitBreaker,
    CircuitOpenError,
    TokenBucket,
)


class TestTokenBucket:
    """Tests for the token bucket rate limiter."""

    @pytest.mark.asyncio
    async def test_immediate_acquire_when_tokens_available(self) -> None:
        """First acquire should be instant when bucket is full."""
        bucket = TokenBucket(rate=10.0)
        start = time.monotonic()
        await bucket.acquire()
        elapsed = time.monotonic() - start
        assert elapsed < 0.1

    @pytest.mark.asyncio
    async def test_rate_limiting(self) -> None:
        """Multiple acquires at a rate faster than the bucket should be throttled."""
        bucket = TokenBucket(rate=5.0)  # 5 per second
        # Drain the bucket
        for _ in range(5):
            await bucket.acquire()
        # Next one should take ~0.2s
        start = time.monotonic()
        await bucket.acquire()
        elapsed = time.monotonic() - start
        assert elapsed >= 0.1  # at least some delay


class TestCircuitBreaker:
    """Tests for the circuit breaker."""

    def test_starts_closed(self) -> None:
        breaker = CircuitBreaker()
        assert breaker.state == "closed"
        breaker.check()  # should not raise

    def test_opens_after_threshold(self) -> None:
        breaker = CircuitBreaker(failure_threshold=3, window=60.0)
        for _ in range(3):
            breaker.record_failure()
        assert breaker.state == "open"
        with pytest.raises(CircuitOpenError):
            breaker.check()

    def test_success_resets(self) -> None:
        breaker = CircuitBreaker(failure_threshold=3)
        breaker.record_failure()
        breaker.record_failure()
        breaker.record_success()
        assert breaker.state == "closed"
        assert len(breaker.failures) == 0

    def test_half_open_after_recovery(self) -> None:
        breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=0.01)
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == "open"
        # Wait for recovery
        time.sleep(0.02)
        breaker.check()  # should transition to half_open
        assert breaker.state == "half_open"
