"""Jinja extension exposing the user's Git configuration."""

import subprocess

from jinja2.ext import Extension


def git_config(key, default=""):
    """Return a Git configuration value, or the default when unavailable."""
    try:
        result = subprocess.run(
            ["git", "config", "--get", key],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return default
    return result.stdout.strip() or default


class GitConfigExtension(Extension):
    """Register git_config() as a global in templates."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.globals["git_config"] = git_config
