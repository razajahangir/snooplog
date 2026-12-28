"""The in-memory rate limiter counts only the current window."""

from app.ratelimit import RateLimiter


def test_rate_limiter_counts_only_the_window() -> None:
    limiter = RateLimiter()
    assert [limiter.hit("a", 60) for _ in range(3)] == [1, 2, 3]
    assert limiter.count("b", 60) == 0
    assert limiter.count("a", 0.0) == 0  # everything is older than a zero-second window
