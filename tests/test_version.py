"""Tests for package version metadata."""

from importlib.metadata import version

import pypkg_factory


def test_package_version_matches_distribution_metadata():
    """The public package version comes from the authoritative metadata."""
    assert pypkg_factory.__version__ == version("pypkg-factory")
