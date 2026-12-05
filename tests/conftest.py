import pytest


@pytest.fixture
def cookies(cookies, monkeypatch):
    """Bake projects without setting up GitHub (the hook must never prompt)."""
    monkeypatch.setenv("PYPKG_FACTORY_GITHUB", "skip")
    return cookies
