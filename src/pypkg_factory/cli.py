"""CLI for pypkg-factory.

Usage:
    uvx pypkg-factory
    uvx pypkg-factory --no-input
    uvx pypkg-factory --list-variables
    uvx pypkg-factory open_source_license=Apache-2.0
    uvx pypkg-factory --github private
    uvx pypkg-factory --no-input --github private
    uvx pypkg-factory -o /path/to/output
    uvx pypkg-factory full_name="Martin TOUZOT" github_username=mtouzot
    uvx pypkg-factory --no-input full_name="Martin TOUZOT" email="mtouzot@example.com"
"""

import json
import os
import urllib.request
from enum import StrEnum
from pathlib import Path

import typer
from cookiecutter.exceptions import FailedHookException
from cookiecutter.main import cookiecutter

from pypkg_factory import __version__

GITHUB_SETUP_ENV = "PYPKG_FACTORY_GITHUB"
DEFAULT_LICENSE = "MIT"
SPDX_LIST_URL = "https://raw.githubusercontent.com/spdx/license-list-data/main/json/licenses.json"


class GitHubSetupMode(StrEnum):
    """How the post-generation hook should handle GitHub setup."""

    ASK = "ask"
    SKIP = "skip"
    PRIVATE = "private"
    PUBLIC = "public"


def _version_callback(value: bool) -> bool:
    """Print the application version and exit when --version is given."""
    if value:
        typer.echo(f"pypkg-factory {__version__}")
        raise typer.Exit()
    return value


def _template_default_license(template_dir: Path) -> str:
    """Return the default open_source_license declared in the template's cookiecutter.json."""
    variables = json.loads((template_dir / "cookiecutter.json").read_text(encoding="utf-8"))
    default = variables.get("open_source_license", DEFAULT_LICENSE)
    return str(default[0] if isinstance(default, list) else default)


def _fetch_spdx_licenses() -> list[dict]:
    """Return every license of the SPDX license list."""
    request = urllib.request.Request(SPDX_LIST_URL, headers={"User-Agent": "pypkg-factory"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)["licenses"]


def _load_spdx_licenses() -> dict[str, dict]:
    """Return the SPDX license list indexed by lowercase identifier."""
    return {item["licenseId"].lower(): item for item in _fetch_spdx_licenses()}


def _deprecated_suggestions(license_id: str, licenses: dict[str, dict]) -> list[str]:
    """Return the non-deprecated identifiers that replace a deprecated GNU-style one."""
    base = license_id.removesuffix("+")
    suffixes = ("-or-later",) if license_id.endswith("+") else ("-only", "-or-later")
    candidates = (licenses.get(f"{base}{suffix}".lower()) for suffix in suffixes)
    return [item["licenseId"] for item in candidates if item and not item.get("isDeprecatedLicenseId")]


def _validate_license(value: str) -> str:
    """Return the canonical SPDX identifier, or exit when it is unknown or deprecated."""
    value = value.strip()
    if value.lower() == DEFAULT_LICENSE.lower():
        return DEFAULT_LICENSE

    try:
        licenses = _load_spdx_licenses()
    except (OSError, KeyError, ValueError) as error:
        typer.echo(f"Warning: could not check '{value}' against the SPDX license list ({error}).", err=True)
        return value

    item = licenses.get(value.lower())
    if item is None:
        typer.echo(f"Error: '{value}' is not an SPDX license identifier (https://spdx.org/licenses/).", err=True)
        raise typer.Exit(code=1)

    canonical = item["licenseId"]
    if item.get("isDeprecatedLicenseId"):
        message = f"Error: '{canonical}' is a deprecated SPDX identifier."
        suggestions = _deprecated_suggestions(canonical, licenses)
        if suggestions:
            message += f" Use {' or '.join(suggestions)} instead."
        typer.echo(message, err=True)
        raise typer.Exit(code=1)
    return canonical


app = typer.Typer(
    help="Generate a Python package from the pypkg-factory template.",
    add_completion=False,
)


def _find_template_dir() -> Path:
    """Locate the template in an installed package or source checkout."""
    package_dir = Path(__file__).parent
    candidates = (package_dir / "template", package_dir.parent.parent)
    for candidate in candidates:
        if (candidate / "cookiecutter.json").is_file():
            return candidate
    raise FileNotFoundError("Could not locate the cookiecutter template")


@app.command(context_settings={"allow_extra_args": True, "allow_interspersed_args": False})
def main(
    ctx: typer.Context,
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show the application version and exit",
        is_eager=True,
        callback=_version_callback,
    ),
    output_dir: Path | None = typer.Option(None, "--output-dir", "-o", help="Where to output the generated project"),
    no_input: bool = typer.Option(False, "--no-input", help="Do not prompt for parameters, use defaults"),
    list_variables: bool = typer.Option(
        False,
        "--list-variables",
        help="List available template variables and their defaults",
    ),
    github: GitHubSetupMode = typer.Option(
        GitHubSetupMode.ASK,
        "--github",
        case_sensitive=False,
        help="GitHub setup: ask, skip, private, or public",
    ),
) -> None:
    """Generate a new Python package from the pypkg-factory template.

    You can pass extra key=value pairs to override template variables:
        uvx pypkg-factory open_source_license=Apache-2.0 full_name="Martin TOUZOT"
    """
    template_dir = _find_template_dir()

    if list_variables:
        cookiecutter_json = template_dir / "cookiecutter.json"
        variables = json.loads(cookiecutter_json.read_text(encoding="utf-8"))
        typer.echo("Available template variables:")
        for key, value in variables.items():
            if key.startswith("_"):
                continue
            if isinstance(value, list):
                typer.echo(f"  {key} (default: {value[0]!r}, choices: {', '.join(value)})")
            else:
                typer.echo(f"  {key} (default: {value!r})")
        raise typer.Exit()

    extra_context = {}
    for arg in ctx.args:
        if "=" not in arg:
            typer.echo(f"Error: extra argument '{arg}' must be in key=value format", err=True)
            raise typer.Exit(code=1)
        key, value = arg.split("=", 1)
        extra_context[key] = value

    extra_context["open_source_license"] = _validate_license(
        extra_context.get("open_source_license", _template_default_license(template_dir))
    )

    github_mode = github
    if no_input and github_mode is GitHubSetupMode.ASK:
        github_mode = GitHubSetupMode.SKIP

    previous_github_mode = os.environ.get(GITHUB_SETUP_ENV)
    os.environ[GITHUB_SETUP_ENV] = github_mode.value
    try:
        try:
            cookiecutter(
                str(template_dir),
                output_dir=str(output_dir) if output_dir else ".",
                no_input=no_input,
                extra_context=extra_context or None,
                keep_project_on_failure=True,
            )
        except FailedHookException as error:
            typer.echo(f"Error: {error}", err=True)
            typer.echo(
                "The generated project directory was kept so you can inspect or recover the partial setup.",
                err=True,
            )
            raise typer.Exit(code=1) from error
    finally:
        if previous_github_mode is None:
            os.environ.pop(GITHUB_SETUP_ENV, None)
        else:
            os.environ[GITHUB_SETUP_ENV] = previous_github_mode


if __name__ == "__main__":
    app()
