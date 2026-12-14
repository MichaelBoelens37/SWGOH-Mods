"""Backend test setup: give every test a fresh rate limiter, so tests that create several profiles
don't trip the limits that real clients face."""
import pytest

from backend.main import app


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    app.state.limiter.reset()
    yield
    app.state.limiter.reset()
