"""Common fixtures for security tests."""
import os
import pytest


@pytest.fixture(autouse=True)
def set_jwt_secret(monkeypatch):
    """Ensure JWT_SECRET is set for all tests (unless explicitly removed)."""
    monkeypatch.setenv("JWT_SECRET", "test-secret-for-testing")
