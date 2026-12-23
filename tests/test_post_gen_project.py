"""Tests for the post-generation GitHub setup flow."""

import importlib.util
import json
import subprocess
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
from cookiecutter.generate import create_env_with_context
from rich.prompt import Confirm, Prompt


def mock_rich_prompts(monkeypatch, answers):
    answers = iter(answers)

    monkeypatch.setattr(
        Confirm,
        "ask",
        lambda *args, **kwargs: next(answers).lower() in {"yes", "y"},
    )

    def fake_prompt(message, *, choices=None, default=None, **kwargs):
        while True:
            answer = next(answers)

            if not answer:
                answer = default

            if choices is None or answer in choices:
                return answer

            print(f"Please enter one of the following: {', '.join(choices)}")

    monkeypatch.setattr(Prompt, "ask", fake_prompt)


@pytest.fixture(autouse=True)
def run_in_temporary_directory(monkeypatch, tmp_path):
    """Hooks write relative to the current directory: never let a test touch the real repository."""
    monkeypatch.chdir(tmp_path)


HOOK_PATH = Path(__file__).parents[1] / "hooks" / "post_gen_project.py"
GITHUB_API = "https://api.github.com"
SPDX_RAW = "https://raw.githubusercontent.com/spdx/license-list-data/main"
SPDX_LIST_URL = f"{SPDX_RAW}/json/licenses.json"


def load_hook(tmp_path, **overrides):
    """Render and load the hook exactly as Cookiecutter does."""
    source = HOOK_PATH.read_text(encoding="utf-8")
    values = {
        "full_name": "Example Owner",
        "github_repo_owner": "example-owner",
        "package_name": "example-repo",
        "project_short_description": "Example project",
        "import_name": "example_repo",
        "first_version": "0.1.0",
        "open_source_license": "ISC",
        "__year": "2024",
    }
    values.update(overrides)
    context = {"cookiecutter": values}
    rendered = create_env_with_context(context).from_string(source).render(**context)
    rendered_path = tmp_path / "post_gen_project.py"
    rendered_path.write_text(rendered, encoding="utf-8")

    spec = importlib.util.spec_from_file_location("rendered_post_gen_project", rendered_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def hook(monkeypatch, tmp_path):
    """Load the hook as a module with predictable rendered values."""
    module = load_hook(tmp_path)
    monkeypatch.setattr(module.shutil, "which", lambda _: "/usr/bin/gh")
    return module


def completed(command, returncode=0, *, stdout="", stderr=""):
    """Build a subprocess result for a mocked command."""
    return subprocess.CompletedProcess(
        args=command,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


def successful(command):
    """Return realistic output for commands that the happy path reads."""
    if command[:3] == ("gh", "config", "get"):
        return completed(command, stdout="ssh\n")
    return completed(command)


def test_declining_setup_has_no_git_or_github_side_effects(hook, monkeypatch, capsys):
    """The default answer leaves the generated files entirely local."""
    monkeypatch.setattr(hook.os, "isatty", lambda _: True)
    monkeypatch.setattr(hook.Confirm, "ask", lambda *args, **kwargs: False)

    def fail_run_command(*command):
        raise AssertionError(f"Unexpected command: {command}")

    monkeypatch.setattr(hook, "run_command", fail_run_command)
    hook.main()

    output = capsys.readouterr().out
    assert "GitHub setup skipped." in output
    assert "without creating a Git commit" in output


def test_visibility_reprompts_and_defaults_to_private(hook, monkeypatch, capsys):
    """Invalid visibility cannot accidentally create a public repository."""
    answers = ["yes", "privte", "", "", "yes"]
    monkeypatch.setattr(hook.os, "isatty", lambda _: True)
    mock_rich_prompts(monkeypatch, answers)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    hook.main()

    create_command = next(command for command in commands if command[:3] == ("gh", "repo", "create"))
    assert "--private" in create_command
    assert "--public" not in create_command
    assert not any(command[:2] == ("gh", "api") and command[2].endswith("/pages") for command in commands)
    output = capsys.readouterr().out
    assert "Please enter one of the following: private, public" in output
    assert "can publish a public website from a private repository" in output
    assert "leave GitHub Pages disabled" in output


def test_final_confirmation_cancels_before_any_write(hook, monkeypatch, capsys):
    """The plan remains read-only until the final confirmation."""
    answers = ["yes", "", "", "no"]
    monkeypatch.setattr(hook.os, "isatty", lambda _: True)
    mock_rich_prompts(monkeypatch, answers)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    hook.main()

    assert not any(command[:3] == ("gh", "repo", "create") for command in commands)
    assert not any(command[0] == "git" for command in commands)
    assert "No repository or Git commit was created" in capsys.readouterr().out


def test_empty_existing_repository_requires_separate_consent(hook, monkeypatch, capsys):
    """An empty repository is connected only after a second explicit yes."""
    answers = iter(["yes", "yes", "", "yes"])
    prompts = []

    monkeypatch.setattr(hook.os, "isatty", lambda _: True)

    def fake_confirm(message, **kwargs):
        prompts.append(message)
        return next(answers).lower() in {"yes", "y"}

    monkeypatch.setattr(hook.Confirm, "ask", fake_confirm)

    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                stdout='{"isEmpty": true, "visibility": "PRIVATE"}',
            )
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    hook.main()

    assert not any(command[:3] == ("gh", "repo", "create") for command in commands)
    assert ("git", "push", "-u", "origin", "main") in commands
    output = capsys.readouterr().out
    assert "Using existing empty repository" in output
    assert any("empty and private" in prompt for prompt in prompts)
    assert "connect to the empty private repository" in output


def test_nonempty_existing_repository_is_never_modified(hook, monkeypatch, capsys):
    """The automatic flow refuses to push to a nonempty repository."""
    answers = iter(["yes"])
    monkeypatch.setattr(hook.os, "isatty", lambda _: True)
    mock_rich_prompts(monkeypatch, answers)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                stdout='{"isEmpty": false, "visibility": "PUBLIC"}',
            )
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    hook.main()

    assert not any(command[0] == "git" for command in commands)
    assert not any(command[:3] == ("gh", "repo", "create") for command in commands)
    assert "will not modify it automatically" in capsys.readouterr().out


def test_explicit_public_mode_supports_noninteractive_automation(hook, monkeypatch):
    """The CLI flag itself is sufficient consent during automation."""
    monkeypatch.setenv(hook.GITHUB_SETUP_ENV, "public")
    monkeypatch.setattr(hook.os, "isatty", lambda _: False)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    assert hook.main() == 0

    create_command = next(command for command in commands if command[:3] == ("gh", "repo", "create"))
    assert "--public" in create_command
    assert any(command[:2] == ("gh", "api") and command[2].endswith("/pages") for command in commands)
    assert (
        "gh",
        "variable",
        "set",
        "DOCS_DEPLOYMENT_ENABLED",
        "--repo",
        "example-owner/example-repo",
        "--body",
        "true",
    ) in commands


def test_github_setup_pins_one_host_when_ambient_host_differs(hook, monkeypatch, capsys):
    """Every GitHub read, write, display, and push targets GitHub.com."""
    monkeypatch.setenv("GH_HOST", "github.corp.example")
    monkeypatch.setenv(hook.GITHUB_SETUP_ENV, "public")
    monkeypatch.setattr(hook.os, "isatty", lambda _: False)
    calls = []

    def fake_subprocess_run(command, **kwargs):
        calls.append((tuple(command), kwargs))
        if command[:3] == ["gh", "repo", "view"]:
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        if command[:3] == ["gh", "config", "get"]:
            return completed(command, stdout="ssh\n")
        return completed(command)

    monkeypatch.setattr(hook.subprocess, "run", fake_subprocess_run)

    assert hook.main() == 0

    github_calls = [(command, kwargs) for command, kwargs in calls if command[0] == "gh"]
    assert github_calls
    assert {command[1] for command, _ in github_calls} == {
        "api",
        "auth",
        "config",
        "repo",
        "variable",
    }
    assert all(kwargs["env"]["GH_HOST"] == hook.GITHUB_HOST for _, kwargs in github_calls)
    assert hook.os.environ["GH_HOST"] == "github.corp.example"
    assert (
        "gh",
        "auth",
        "status",
        "--hostname",
        hook.GITHUB_HOST,
        "--active",
    ) in [command for command, _ in github_calls]
    assert (
        "git",
        "remote",
        "add",
        "origin",
        "git@github.com:example-owner/example-repo.git",
    ) in [command for command, _ in calls]
    output = capsys.readouterr().out
    assert "https://github.com/example-owner/example-repo" in output
    assert "github.corp.example" not in output


def test_explicit_private_mode_leaves_pages_disabled(hook, monkeypatch, capsys):
    """Private automation does not silently publish a public Pages site."""
    monkeypatch.setenv(hook.GITHUB_SETUP_ENV, "private")
    monkeypatch.setattr(hook.os, "isatty", lambda _: False)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    assert hook.main() == 0

    assert not any(command[:2] == ("gh", "api") and command[2].endswith("/pages") for command in commands)
    assert (
        "gh",
        "variable",
        "set",
        "DOCS_DEPLOYMENT_ENABLED",
        "--repo",
        "example-owner/example-repo",
        "--body",
        "false",
    ) in commands
    output = capsys.readouterr().out
    assert "Pages will remain disabled for the private repository" in output
    assert "leave GitHub Pages disabled" in output
    assert "documentation deployment workflow paused" in output.lower()


@pytest.mark.parametrize(
    ("protocol", "remote_url"),
    [
        ("ssh", "git@github.com:example-owner/example-repo.git"),
        ("https", "https://github.com/example-owner/example-repo.git"),
    ],
)
def test_push_uses_github_cli_git_protocol(hook, monkeypatch, protocol, remote_url):
    """The first push uses the transport already configured in GitHub CLI."""
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "config", "get"):
            return completed(command, stdout=f"{protocol}\n")
        return completed(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    configured_protocol = hook.github_git_protocol()
    assert configured_protocol == protocol
    assert hook.add_remote_and_push(configured_protocol) is True
    assert ("git", "remote", "add", "origin", remote_url) in commands


def test_https_setup_configures_git_credentials(hook, monkeypatch, capsys):
    """HTTPS automation teaches Git to use the authenticated GitHub CLI."""
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        return completed(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.configure_git_credentials("https") is True
    assert (
        "gh",
        "auth",
        "setup-git",
        "--hostname",
        hook.GITHUB_HOST,
    ) in commands
    assert "Git configured to use GitHub CLI credentials" in capsys.readouterr().out


def test_ssh_setup_does_not_change_git_credentials(hook, monkeypatch):
    """SSH setup leaves the user's Git credential helper unchanged."""

    def fail_run_command(*command):
        raise AssertionError(f"Unexpected command: {command}")

    monkeypatch.setattr(hook, "run_command", fail_run_command)

    assert hook.configure_git_credentials("ssh") is True


def test_https_credential_failure_stops_before_git_or_github_writes(hook, monkeypatch, capsys):
    """A credential-helper failure does not create local or remote repository state."""
    answers = iter(["yes", "", "", "yes"])
    monkeypatch.setattr(hook.os, "isatty", lambda _: True)
    mock_rich_prompts(monkeypatch, answers)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        if command[:3] == ("gh", "config", "get"):
            return completed(command, stdout="https\n")
        if command[:3] == ("gh", "auth", "setup-git"):
            return completed(command, returncode=1, stderr="credential helper failed")
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.main() == 1
    assert not any(command[0] == "git" for command in commands)
    assert not any(command[:3] == ("gh", "repo", "create") for command in commands)
    output = capsys.readouterr().out
    assert "Could not configure Git credentials for HTTPS" in output
    assert "Git credential setup did not complete" in output


def test_commit_failure_reports_partial_local_git_state(hook, monkeypatch, capsys):
    """A late local failure does not claim that no local repository was created."""
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:2] == ("git", "commit"):
            return completed(command, returncode=1, stderr="Author identity unknown")
        return completed(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.initialize_git() is False
    assert commands[0] == ("git", "init", "-b", "main")
    assert commands[1] == ("git", "add", ".")
    output = capsys.readouterr().out
    assert "Could not create the first Git commit: Author identity unknown" in output
    assert "GitHub setup stopped before creating or modifying a GitHub repository." in output


def test_unsupported_git_protocol_stops_before_writes(hook, monkeypatch, capsys):
    """An unexpected GitHub CLI configuration is reported before setup writes."""

    def fake_run_command(*command):
        return completed(command, stdout="file\n")

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.github_git_protocol() is None
    output = capsys.readouterr().out
    assert "unsupported Git protocol: file" in output
    assert "gh config set git_protocol ssh" in output


def test_remote_settings_precede_first_push_and_push_failure_is_reported(hook, monkeypatch, capsys):
    """The first workflow starts configured, and a rejected push stays visible."""
    answers = iter(["yes", "", "yes", "yes"])
    monkeypatch.setattr(hook.os, "isatty", lambda _: True)
    mock_rich_prompts(monkeypatch, answers)
    commands = []

    def fake_run_command(*command):
        commands.append(command)
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        if command[:2] == ("git", "push"):
            return completed(command, returncode=1, stderr="push rejected")
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)
    assert hook.main() == 1

    push_index = commands.index(("git", "push", "-u", "origin", "main"))
    settings_indexes = [
        index
        for index, command in enumerate(commands)
        if command[:2] == ("gh", "api") or command[:3] == ("gh", "variable", "set")
    ]
    assert settings_indexes
    assert all(index < push_index for index in settings_indexes)
    output = capsys.readouterr().out
    assert "Could not push main to GitHub: push rejected" in output
    assert "To publish to PyPI" not in output
    assert "GitHub setup did not complete" in output


def test_explicit_automation_failure_returns_nonzero(hook, monkeypatch, capsys):
    """Automation can reliably detect a requested GitHub setup failure."""
    monkeypatch.setenv(hook.GITHUB_SETUP_ENV, "public")
    monkeypatch.setattr(hook.os, "isatty", lambda _: False)

    def fake_run_command(*command):
        if command[:3] == ("gh", "repo", "view"):
            return completed(
                command,
                returncode=1,
                stderr="Could not resolve to a Repository",
            )
        if command[:3] == ("gh", "repo", "create"):
            return completed(command, returncode=1, stderr="permission denied")
        return successful(command)

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.main() == 1
    output = capsys.readouterr().out
    assert "Could not create GitHub repository: permission denied" in output
    assert "GitHub setup did not complete" in output


def test_pages_failure_is_reported_without_false_success(hook, monkeypatch, capsys):
    """Failed Pages API calls do not claim that Pages was enabled."""

    def fake_run_command(*command):
        return completed(command, returncode=1, stderr="permission denied")

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.enable_github_pages() is False
    output = capsys.readouterr().out
    assert "Could not configure GitHub Pages" in output
    assert "Pages enabled" not in output


def test_docs_deployment_failure_is_reported_with_recovery_command(hook, monkeypatch, capsys):
    """A failed repository-variable write includes an exact recovery command."""

    def fake_run_command(*command):
        return completed(command, returncode=1, stderr="permission denied")

    monkeypatch.setattr(hook, "run_command", fake_run_command)

    assert hook.configure_docs_deployment(False) is False
    output = capsys.readouterr().out
    assert "Could not configure the documentation deployment workflow" in output
    assert ("gh variable set DOCS_DEPLOYMENT_ENABLED --repo example-owner/example-repo --body false") in output


@pytest.mark.parametrize(
    "description",
    [
        "Ends with a backslash \\",
        "Spans two lines\nwithout breaking the hook",
        r"Uses a Windows path C:\new\tools",
    ],
)
def test_description_is_rendered_as_a_safe_string_literal(tmp_path, description):
    """Rendered descriptions preserve newlines and backslashes without syntax errors."""
    hook = load_hook(tmp_path, project_short_description=description)

    assert hook.DESCRIPTION == description


def test_all_hook_template_values_are_rendered_safely(tmp_path):
    """Quotes, backslashes, and newlines cannot corrupt the rendered hook."""
    values = {
        "github_repo_owner": 'owner"\\\nnext',
        "package_name": 'repo"\\\nnext',
        "import_name": 'module"\\\nnext',
    }

    hook = load_hook(tmp_path, **values)

    assert hook.OWNER == values["github_repo_owner"]
    assert hook.REPO == values["package_name"]
    assert hook.IMPORT_NAME == values["import_name"]


class FakeResponse:
    """Minimal context manager standing in for a urllib response."""

    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def read(self):
        return self._payload


@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    """Run hooks in an empty project directory, with every network call served from `routes`."""
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    routes = {}
    requested = []

    def fake_urlopen(request, timeout=None):
        url = request.full_url
        requested.append(url)
        if url not in routes:
            raise AssertionError(f"Unexpected network access: {url}")
        payload = routes[url]
        if isinstance(payload, Exception):
            raise payload
        if not isinstance(payload, bytes):
            payload = (payload if isinstance(payload, str) else json.dumps(payload)).encode("utf-8")
        return FakeResponse(payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return SimpleNamespace(
        routes=routes,
        requested=requested,
        load=lambda **overrides: load_hook(tmp_path, **overrides),
    )


def spdx_list(*entries):
    """Build a minimal SPDX license list payload from (id, deprecated) pairs."""
    return {"licenses": [{"licenseId": name, "isDeprecatedLicenseId": deprecated} for name, deprecated in entries]}


def write_mit_template(content):
    """Create `_license/MIT.md` the way Cookiecutter renders it before the hook runs."""
    Path("_license").mkdir()
    Path("_license", "MIT.md").write_bytes(content)


def test_mit_is_copied_from_the_template_without_any_network_access(sandbox):
    """The default license comes from the rendered _license/MIT.md, so generation works offline."""
    hook = sandbox.load(open_source_license="MIT")
    write_mit_template(b"MIT License\r\n\r\nCopyright (c) 2031 Jane Doe\r\n\r\n\r\n")

    assert hook.prepare_license() is True

    assert Path(hook.LICENSE_FILE).read_bytes() == b"MIT License\n\nCopyright (c) 2031 Jane Doe\n"
    assert not Path("_license").exists()
    assert sandbox.requested == []


@pytest.mark.parametrize(
    ("spdx_id", "key"),
    [
        ("BSD-3-Clause", "bsd-3-clause"),
        ("ISC", "isc"),
        ("Apache-2.0", "apache-2.0"),
        ("MPL-2.0", "mpl-2.0"),
        ("GPL-3.0-or-later", "gpl-3.0"),
        ("AGPL-3.0-or-later", "agpl-3.0"),
    ],
)
def test_known_licenses_use_their_github_key_without_extra_requests(sandbox, spdx_id, key):
    """Known identifiers map straight to a GitHub key and skip the SPDX list lookup."""
    sandbox.routes[f"{GITHUB_API}/licenses/{key}"] = {"body": f"Text of {spdx_id}\n"}
    hook = sandbox.load(open_source_license=spdx_id)

    assert hook.prepare_license() is True

    assert Path(hook.LICENSE_FILE).read_text(encoding="utf-8") == f"Text of {spdx_id}\n"
    assert sandbox.requested == [f"{GITHUB_API}/licenses/{key}"]


def test_download_fills_the_year_and_holder_placeholders(sandbox):
    """GitHub's [year] and [fullname] markers are replaced with the generated values."""
    sandbox.routes[f"{GITHUB_API}/licenses/isc"] = {
        "body": "ISC License\n\nCopyright (c) [year], [fullname]\n\nPermission to use.\n"
    }
    hook = sandbox.load(open_source_license="ISC", full_name="Jane Doe", __year="2031")

    assert hook.prepare_license() is True

    text = Path(hook.LICENSE_FILE).read_text(encoding="utf-8")
    assert "Copyright (c) 2031, Jane Doe" in text
    assert "[year]" not in text
    assert "[fullname]" not in text


def test_downloaded_text_is_normalized_to_lf_and_one_final_newline(sandbox):
    """CRLF line endings and extra blank lines never reach the LICENSE file."""
    sandbox.routes[f"{GITHUB_API}/licenses/isc"] = {"body": "First\r\n\r\nSecond\r\n\r\n\r\n"}
    hook = sandbox.load(open_source_license="ISC")

    assert hook.prepare_license() is True

    assert Path(hook.LICENSE_FILE).read_bytes() == b"First\n\nSecond\n"


def test_other_licenses_are_resolved_through_the_github_list(sandbox):
    """An identifier missing from the known table is looked up in the GitHub license list."""
    sandbox.routes[SPDX_LIST_URL] = spdx_list(("Unlicense", False))
    sandbox.routes[f"{GITHUB_API}/licenses?per_page=100"] = [{"key": "unlicense", "spdx_id": "Unlicense"}]
    sandbox.routes[f"{GITHUB_API}/licenses/unlicense"] = {"body": "This is free and unencumbered software.\n"}
    hook = sandbox.load(open_source_license="Unlicense")

    assert hook.prepare_license() is True

    assert Path(hook.LICENSE_FILE).read_text(encoding="utf-8") == "This is free and unencumbered software.\n"


def test_spdx_texts_are_the_fallback_when_the_github_api_fails(sandbox, capsys):
    """A rate-limited GitHub API falls back to the SPDX reference text."""
    sandbox.routes[SPDX_LIST_URL] = spdx_list(("Zlib", False))
    sandbox.routes[f"{GITHUB_API}/licenses?per_page=100"] = OSError("rate limit exceeded")
    sandbox.routes[f"{SPDX_RAW}/text/Zlib.txt"] = (
        "Copyright (c) <year> <copyright holders>\n\nThis software is provided as-is.\n"
    )
    hook = sandbox.load(open_source_license="Zlib", full_name="Jane Doe", __year="2031")

    assert hook.prepare_license() is True

    assert Path(hook.LICENSE_FILE).read_text(encoding="utf-8").startswith("Copyright (c) 2031 Jane Doe\n")
    output = capsys.readouterr().out
    assert "trying the SPDX list" in output
    assert "downloaded from the SPDX license list" in output


def test_selected_license_replaces_the_template_license_file(sandbox):
    """The selector rewrites the template's own file and never creates a second license file."""
    hook = sandbox.load(open_source_license="ISC")
    Path(hook.LICENSE_FILE).write_text("Stale template text\n", encoding="utf-8")
    sandbox.routes[f"{GITHUB_API}/licenses/isc"] = {"body": "ISC License\n"}

    assert hook.prepare_license() is True

    assert Path(hook.LICENSE_FILE).read_text(encoding="utf-8") == "ISC License\n"
    assert sorted(path.name for path in Path.cwd().iterdir()) == [hook.LICENSE_FILE]


@pytest.mark.parametrize("license_id", ["MIT", "ISC"])
def test_a_template_repository_is_never_modified(sandbox, capsys, license_id):
    """Running the hook next to cookiecutter.json leaves every file untouched, even on failure."""
    hook = sandbox.load(open_source_license=license_id)
    Path("cookiecutter.json").write_text("{}", encoding="utf-8")
    Path(hook.LICENSE_FILE).write_text("The repository's own license\n", encoding="utf-8")
    Path("_license").mkdir()
    Path("_license", "MIT.md").write_text("MIT License\n", encoding="utf-8")

    assert hook.prepare_license() is False

    assert Path(hook.LICENSE_FILE).read_text(encoding="utf-8") == "The repository's own license\n"
    assert Path("_license", "MIT.md").exists()
    assert sandbox.requested == []
    assert "not a generated project" in capsys.readouterr().out


def test_failure_removes_the_stale_template_license_file(sandbox, capsys):
    """A failed download never leaves a file that describes the wrong license."""
    hook = sandbox.load(open_source_license="Apache-2.0")
    Path(hook.LICENSE_FILE).write_text("Stale MIT text\n", encoding="utf-8")
    sandbox.routes[f"{GITHUB_API}/licenses/apache-2.0"] = OSError("offline")
    sandbox.routes[SPDX_LIST_URL] = OSError("offline")

    assert hook.prepare_license() is False

    assert not Path(hook.LICENSE_FILE).exists()
    assert "was removed" in capsys.readouterr().out


def test_placeholders_are_only_filled_in_the_first_lines(sandbox):
    """The legal body, such as the GPL appendix, is never rewritten."""
    hook = sandbox.load(full_name="Jane Doe", __year="2031")
    head = "Copyright (c) <year> <owner>\n"
    body = "\n".join(["filler"] * 6) + "\nCopyright (C) <year> <name of author>\n"

    result = hook.fill_copyright_line(head + body)

    assert result.startswith("Copyright (c) 2031 Jane Doe\n")
    assert result.endswith("Copyright (C) <year> <name of author>\n")


def test_deprecated_identifier_is_refused_without_writing_a_license(sandbox, capsys):
    """A deprecated SPDX identifier stops before any license text is downloaded."""
    sandbox.routes[SPDX_LIST_URL] = spdx_list(("GPL-3.0", True), ("GPL-3.0-only", False))
    hook = sandbox.load(open_source_license="GPL-3.0")

    assert hook.prepare_license() is False

    assert not Path(hook.LICENSE_FILE).exists()
    assert sandbox.requested == [SPDX_LIST_URL]
    assert "deprecated SPDX identifier" in capsys.readouterr().out


def test_unknown_identifier_is_refused(sandbox, capsys):
    """An identifier absent from the SPDX list does not create a LICENSE file."""
    sandbox.routes[SPDX_LIST_URL] = spdx_list(("MIT", False))
    hook = sandbox.load(open_source_license="Not-A-License")

    assert hook.prepare_license() is False

    assert not Path(hook.LICENSE_FILE).exists()
    assert "not in the SPDX license list" in capsys.readouterr().out


def test_download_failure_is_reported_and_writes_no_license(sandbox, capsys):
    """Offline generation of a downloaded license reports the problem clearly."""
    sandbox.routes[f"{GITHUB_API}/licenses/apache-2.0"] = OSError("offline")
    sandbox.routes[SPDX_LIST_URL] = OSError("offline")
    hook = sandbox.load(open_source_license="Apache-2.0")

    assert hook.prepare_license() is False

    assert not Path(hook.LICENSE_FILE).exists()
    output = capsys.readouterr().out
    assert "Could not get the Apache-2.0 license text" in output
    assert "network connection" in output


def test_main_stops_before_git_and_github_when_the_license_fails(sandbox, monkeypatch, capsys):
    """No Git or GitHub command runs when the LICENSE file cannot be created."""
    sandbox.routes[SPDX_LIST_URL] = spdx_list(("GPL-3.0", True))
    hook = sandbox.load(open_source_license="GPL-3.0")

    def fail_run_command(*command):
        raise AssertionError(f"Unexpected command: {command}")

    monkeypatch.setattr(hook, "run_command", fail_run_command)

    assert hook.main() == 1
    assert "LICENSE file could not be created" in capsys.readouterr().out


def test_full_name_is_rendered_as_a_safe_string_literal(sandbox):
    """Quotes, backslashes, and newlines in the name cannot corrupt the rendered hook."""
    name = 'Jane "J" \\ Doe\nnext'

    hook = sandbox.load(full_name=name)

    assert hook.FULL_NAME == name
