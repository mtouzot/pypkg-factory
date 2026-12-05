import pytest


@pytest.fixture
def cookies(cookies, monkeypatch):
    """Génère les projets sans configurer GitHub (le hook ne doit jamais poser de question)."""
    monkeypatch.setenv("PYPKG_FACTORY_GITHUB", "skip")
    return cookies
