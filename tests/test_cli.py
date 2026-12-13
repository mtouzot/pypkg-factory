"""Tests for the pypkg-factory CLI.

These tests cover locating the bundled template, listing variables, and
forwarding extra_context values when generating projects.
"""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from pypkg_factory import cli

SPDX_LICENSES = [
    {"licenseId": "Apache-2.0", "isDeprecatedLicenseId": False},
    {"licenseId": "ISC", "isDeprecatedLicenseId": False},
    {"licenseId": "MIT", "isDeprecatedLicenseId": False},
    {"licenseId": "GPL-2.0+", "isDeprecatedLicenseId": True},
    {"licenseId": "GPL-2.0-or-later", "isDeprecatedLicenseId": False},
    {"licenseId": "GPL-3.0", "isDeprecatedLicenseId": True},
    {"licenseId": "GPL-3.0-only", "isDeprecatedLicenseId": False},
    {"licenseId": "GPL-3.0-or-later", "isDeprecatedLicenseId": False},
    {"licenseId": "Unlicense", "isDeprecatedLicenseId": False},
    {"licenseId": "Zlib", "isDeprecatedLicenseId": False},
]


def test_readme_direct_cookiecutter_command_keeps_failed_projects():
    """The documented fallback preserves output when a hook fails."""
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")

    assert ("cookiecutter --keep-project-on-failure gh:mtouzot/pypkg-factory") in readme


def test_find_template_dir_in_source_checkout(monkeypatch, tmp_path):
    """Use the repository root when the CLI is running from src/."""
    module_path = tmp_path / "src" / "pypkg_factory" / "cli.py"
    module_path.parent.mkdir(parents=True)
    (tmp_path / "cookiecutter.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cli, "__file__", str(module_path))

    assert cli._find_template_dir() == tmp_path


def test_find_template_dir_in_installed_package(monkeypatch, tmp_path):
    """Use package data when the CLI is installed from a wheel."""
    package_dir = tmp_path / "site-packages" / "pypkg_factory"
    template_dir = package_dir / "template"
    template_dir.mkdir(parents=True)
    (template_dir / "cookiecutter.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cli, "__file__", str(package_dir / "cli.py"))

    assert cli._find_template_dir() == template_dir


def test_list_variables(monkeypatch, tmp_path):
    """List public variables and exit without generating a project."""
    variables = {
        "full_name": "Example User",
        "_copy_without_render": ["*.html"],
        "package_name": "{{ cookiecutter.project_name }}",
    }
    (tmp_path / "cookiecutter.json").write_text(json.dumps(variables), encoding="utf-8")
    monkeypatch.setattr(cli, "_find_template_dir", lambda: tmp_path)

    def fail_cookiecutter(*args, **kwargs):
        raise AssertionError("cookiecutter should not run when listing variables")

    monkeypatch.setattr(cli, "cookiecutter", fail_cookiecutter)
    result = CliRunner().invoke(cli.app, ["--list-variables"])

    assert result.exit_code == 0
    assert result.output.splitlines() == [
        "Available template variables:",
        "  full_name (default: 'Example User')",
        "  package_name (default: '{{ cookiecutter.project_name }}')",
    ]


def test_no_input_skips_github_setup_by_default(monkeypatch, tmp_path):
    """Non-interactive generation requires an explicit GitHub opt-in."""
    (tmp_path / "cookiecutter.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cli, "_find_template_dir", lambda: tmp_path)
    observed_modes = []

    def fake_cookiecutter(*args, **kwargs):
        observed_modes.append(os.environ[cli.GITHUB_SETUP_ENV])

    monkeypatch.setattr(cli, "cookiecutter", fake_cookiecutter)
    result = CliRunner().invoke(cli.app, ["--no-input"])

    assert result.exit_code == 0
    assert observed_modes == ["skip"]
    assert cli.GITHUB_SETUP_ENV not in os.environ


def test_explicit_github_mode_is_forwarded_and_environment_restored(monkeypatch, tmp_path):
    """The CLI forwards explicit consent without leaking process state."""
    (tmp_path / "cookiecutter.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cli, "_find_template_dir", lambda: tmp_path)
    monkeypatch.setenv(cli.GITHUB_SETUP_ENV, "private")
    observed_modes = []
    observed_options = []

    def fake_cookiecutter(*args, **kwargs):
        observed_modes.append(os.environ[cli.GITHUB_SETUP_ENV])
        observed_options.append(kwargs)

    monkeypatch.setattr(cli, "cookiecutter", fake_cookiecutter)
    result = CliRunner().invoke(
        cli.app,
        ["--no-input", "--github", "public"],
    )

    assert result.exit_code == 0
    assert observed_modes == ["public"]
    assert observed_options[0]["keep_project_on_failure"] is True
    assert os.environ[cli.GITHUB_SETUP_ENV] == "private"


def test_failed_github_hook_is_detectable_and_keeps_generated_project(monkeypatch, tmp_path):
    """A failed explicit setup exits nonzero without deleting generated files."""
    (tmp_path / "cookiecutter.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cli, "_find_template_dir", lambda: tmp_path)

    def fake_cookiecutter(*args, **kwargs):
        assert kwargs["keep_project_on_failure"] is True
        raise cli.FailedHookException("post-generation hook failed")

    monkeypatch.setattr(cli, "cookiecutter", fake_cookiecutter)
    result = CliRunner().invoke(
        cli.app,
        ["--no-input", "--github", "private"],
    )

    assert result.exit_code == 1
    assert "post-generation hook failed" in result.output
    assert "project directory was kept" in result.output
    assert cli.GITHUB_SETUP_ENV not in os.environ


def test_extra_context_single_value(cookies):
    """Test that a single extra_context value overrides defaults."""
    result = cookies.bake(extra_context={"package_name": "test-package"})
    assert result.exit_code == 0
    assert result.project_path.name == "test-package"
    assert result.project_path.is_dir()


def test_extra_context_multiple_values(cookies):
    """Test that multiple extra_context values work together."""
    result = cookies.bake(
        extra_context={
            "package_name": "my-package",
            "full_name": "Martin TOUZOT",
            "email": "mtouzot@example.com",
        },
    )
    assert result.exit_code == 0
    assert result.project_path.name == "my-package"

    # Verify values in pyproject.toml
    content = (result.project_path / "pyproject.toml").read_text()
    assert 'name = "my-package"' in content
    assert "Martin TOUZOT" in content
    assert "mtouzot@example.com" in content


def test_extra_context_with_equals_in_value(cookies):
    """Test that values containing = are handled correctly."""
    result = cookies.bake(
        extra_context={
            "package_name": "test-pkg",
            "project_short_description": "A package with = in description",
        },
    )
    assert result.exit_code == 0
    content = (result.project_path / "pyproject.toml").read_text()
    assert "A package with = in description" in content


def test_extra_context_with_empty_value(cookies):
    """Test that empty string values are accepted."""
    result = cookies.bake(
        extra_context={
            "package_name": "empty-test",
            "project_short_description": "",
        },
    )
    assert result.exit_code == 0
    assert result.project_path.name == "empty-test"


def test_extra_context_with_quotes_in_value(cookies):
    """Test that quoted values work correctly in generated TOML."""
    result = cookies.bake(
        extra_context={
            "package_name": "quoted-test",
            "full_name": 'Test "Nickname" User',
        },
    )
    assert result.exit_code == 0
    content = (result.project_path / "pyproject.toml").read_text()
    # The quotes should be escaped in TOML
    assert 'Test \\"Nickname\\" User' in content


def test_extra_context_overrides_defaults(cookies):
    """Test that extra_context values override cookiecutter.json defaults."""
    result = cookies.bake(
        extra_context={
            "package_name": "override-test",
            "project_name": "Override Test Project",
            "first_version": "1.0.0",
        },
    )
    assert result.exit_code == 0

    content = (result.project_path / "pyproject.toml").read_text()
    assert 'version = "1.0.0"' in content

    readme_content = (result.project_path / "README.md").read_text()
    assert "Override Test Project" in readme_content


def test_extra_context_preserves_special_chars(cookies):
    """Test that special characters in values are preserved."""
    result = cookies.bake(
        extra_context={
            "package_name": "special-test",
            "project_short_description": "Testing: colons, semicolons; and more!",
        },
    )
    assert result.exit_code == 0
    content = (result.project_path / "pyproject.toml").read_text()
    assert "Testing: colons, semicolons; and more!" in content


@pytest.fixture
def license_cli(monkeypatch, tmp_path):
    """Run the CLI against a temporary template and record what Cookiecutter would receive."""
    monkeypatch.setattr(cli, "_find_template_dir", lambda: tmp_path)
    contexts = []
    monkeypatch.setattr(cli, "cookiecutter", lambda *args, **kwargs: contexts.append(kwargs["extra_context"]))
    spdx_calls = []

    def no_network():
        raise AssertionError("The SPDX license list must not be downloaded here")

    monkeypatch.setattr(cli, "_fetch_spdx_licenses", no_network)

    def run(*args, variables=None, spdx=None):
        if variables is None:
            variables = {"open_source_license": "MIT"}
        (tmp_path / "cookiecutter.json").write_text(json.dumps(variables), encoding="utf-8")
        if spdx is not None:

            def fetch():
                spdx_calls.append(1)
                if isinstance(spdx, Exception):
                    raise spdx
                return spdx

            monkeypatch.setattr(cli, "_fetch_spdx_licenses", fetch)
        return CliRunner().invoke(cli.app, ["--no-input", "--github", "skip", *args])

    return SimpleNamespace(run=run, contexts=contexts, spdx_calls=spdx_calls)


def test_default_license_comes_from_cookiecutter_json(license_cli):
    """Without any argument, the template's own default license is forwarded, offline."""
    result = license_cli.run()

    assert result.exit_code == 0
    assert license_cli.contexts == [{"open_source_license": "MIT"}]


@pytest.mark.parametrize(
    ("default", "expected"),
    [
        ("mit", "MIT"),
        ("apache-2.0", "Apache-2.0"),
        ("gpl-3.0-or-later", "GPL-3.0-or-later"),
        (["isc", "MIT"], "ISC"),
    ],
)
def test_license_default_in_cookiecutter_json_is_always_normalized(license_cli, default, expected):
    """A badly cased default, or the first item of a list, reaches Cookiecutter in canonical form."""
    result = license_cli.run(variables={"open_source_license": default}, spdx=SPDX_LICENSES)

    assert result.exit_code == 0
    assert license_cli.contexts == [{"open_source_license": expected}]


def test_missing_license_variable_falls_back_to_mit(license_cli):
    """A template without open_source_license still produces an MIT project."""
    result = license_cli.run(variables={"project_name": "x"})

    assert result.exit_code == 0
    assert license_cli.contexts[0]["open_source_license"] == "MIT"


def test_license_argument_overrides_the_default_and_is_normalized(license_cli):
    """A key=value argument wins over cookiecutter.json, with the canonical case."""
    result = license_cli.run("open_source_license=apache-2.0", spdx=SPDX_LICENSES)

    assert result.exit_code == 0
    assert license_cli.contexts == [{"open_source_license": "Apache-2.0"}]


def test_other_licenses_are_checked_against_the_spdx_list(license_cli):
    """An identifier outside the known set is validated online and gets its canonical case."""
    result = license_cli.run("open_source_license=unlicense", spdx=SPDX_LICENSES)

    assert result.exit_code == 0
    assert license_cli.contexts == [{"open_source_license": "Unlicense"}]
    assert len(license_cli.spdx_calls) == 1


@pytest.mark.parametrize(
    ("identifier", "suggestion"),
    [
        ("GPL-3.0", "Use GPL-3.0-only or GPL-3.0-or-later instead."),
        ("GPL-2.0+", "Use GPL-2.0-or-later instead."),
    ],
)
def test_deprecated_license_is_refused_with_its_replacements(license_cli, identifier, suggestion):
    """Deprecated identifiers stop the CLI before generation and suggest the modern ones."""
    result = license_cli.run(f"open_source_license={identifier}", spdx=SPDX_LICENSES)

    assert result.exit_code == 1
    assert f"'{identifier}' is a deprecated SPDX identifier" in result.output
    assert suggestion in result.output
    assert license_cli.contexts == []


def test_deprecated_license_in_cookiecutter_json_is_refused(license_cli):
    """The default declared in cookiecutter.json is validated like a command-line value."""
    result = license_cli.run(variables={"open_source_license": "GPL-3.0"}, spdx=SPDX_LICENSES)

    assert result.exit_code == 1
    assert "deprecated SPDX identifier" in result.output
    assert license_cli.contexts == []


def test_unknown_license_is_refused(license_cli):
    """An identifier absent from the SPDX list never reaches Cookiecutter."""
    result = license_cli.run("open_source_license=Not-A-License", spdx=SPDX_LICENSES)

    assert result.exit_code == 1
    assert "'Not-A-License' is not an SPDX license identifier" in result.output
    assert license_cli.contexts == []


def test_empty_license_is_refused(license_cli):
    """An empty value is not silently replaced by the default."""
    result = license_cli.run("open_source_license=", spdx=SPDX_LICENSES)

    assert result.exit_code == 1
    assert license_cli.contexts == []


def test_unreachable_spdx_list_only_warns(license_cli):
    """Offline, an unverifiable identifier is forwarded with a warning; the hook checks it later."""
    result = license_cli.run("open_source_license=Zlib", spdx=OSError("offline"))

    assert result.exit_code == 0
    assert "could not check 'Zlib' against the SPDX license list" in result.output
    assert license_cli.contexts == [{"open_source_license": "Zlib"}]


@pytest.mark.parametrize("option", ["--license", "--list-licenses"])
def test_license_options_no_longer_exist(license_cli, option):
    """The license is chosen with open_source_license=..., never with a dedicated option."""
    result = license_cli.run(option, "ISC")

    assert result.exit_code == 2
    assert license_cli.contexts == []
