# Source - https://stackoverflow.com/a/78082532
# Posted by Maxim Suslov
# Retrieved 2026-12-10, License - CC BY-SA 4.0
"""PyPkg Factory - A modern Python package template."""

import tomllib
from pathlib import Path

__version__ = "unknown"
# adopt path to your pyproject.toml
# pyproject_toml_file = Path(__file__).parent / "pyproject.toml"
pyproject_toml_file = Path("pyproject.toml")
if pyproject_toml_file.exists() and pyproject_toml_file.is_file():
    with pyproject_toml_file.open("rb") as f:
        data = tomllib.load(f)
    # check project.version
    if "project" in data and "version" in data["project"]:
        __version__ = data["project"]["version"]
    # check tool.poetry.version
    elif "tool" in data and "poetry" in data["tool"] and "version" in data["tool"]["poetry"]:
        __version__ = data["tool"]["poetry"]["version"]
