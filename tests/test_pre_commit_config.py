import os
import re
import shutil
import subprocess
import tomllib

import pytest
import yaml  # installed as a dependency of cookiecutter

CONFIG_NAME = ".pre-commit-config.yaml"
TOOL_TO_PACKAGE = {"cz": "commitizen"}
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


@pytest.fixture
def project(cookies):
    result = cookies.bake()
    assert result.exit_code == 0
    return result.project_path


@pytest.fixture
def config(project):
    return yaml.safe_load((project / CONFIG_NAME).read_text(encoding="utf-8"))


def all_hooks(config):
    return [hook for repo in config["repos"] for hook in repo["hooks"]]


def hook_by_id(config, hook_id):
    matches = [hook for hook in all_hooks(config) if hook["id"] == hook_id]
    assert len(matches) == 1, f"expected exactly one hook {hook_id!r}, found {len(matches)}"
    return matches[0]


def remote_repos(config):
    return [repo for repo in config["repos"] if repo["repo"] not in {"local", "meta"}]


def stages_of(config, hook):
    return hook.get("stages", config.get("default_stages", ["pre-commit"]))


def declared_packages(project):
    """Return every package listed in the baked project's dependency groups."""
    pyproject = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    names = set()
    for group in pyproject.get("dependency-groups", {}).values():
        for item in group:
            if isinstance(item, str):
                names.add(re.split(r"[<>=!~\[ ;]", item, maxsplit=1)[0].lower())
    return names


# --- File and syntax -------------------------------------------------------------------------


def test_config_exists_and_is_valid_yaml(project):
    path = project / CONFIG_NAME
    assert path.is_file()
    assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict)


def test_config_has_no_unrendered_jinja(project):
    text = (project / CONFIG_NAME).read_text(encoding="utf-8")
    assert "{{" not in text
    assert "{%" not in text


def test_config_has_no_leftover_placeholder_comments(project):
    text = (project / CONFIG_NAME).read_text(encoding="utf-8")
    assert "à figer" not in text


def test_hook_ids_are_unique(config):
    ids = [hook["id"] for hook in all_hooks(config)]
    assert len(ids) == len(set(ids))


# --- Supply chain ----------------------------------------------------------------------------


def test_remote_repos_are_pinned_to_a_commit_sha(config):
    for repo in remote_repos(config):
        assert COMMIT_SHA.fullmatch(str(repo["rev"])), (
            f"{repo['repo']} is not pinned to a commit SHA (run `pre-commit autoupdate --freeze`)"
        )


# --- Stages ----------------------------------------------------------------------------------


def test_hooks_run_at_commit_time_unless_stated_otherwise(config):
    assert config.get("default_stages") == ["pre-commit"]


def test_installed_hook_types_cover_the_stages_in_use(config):
    installed = set(config.get("default_install_hook_types", ["pre-commit"]))
    used = {stage for hook in all_hooks(config) for stage in stages_of(config, hook)}
    assert used <= installed | {"manual"}


def test_commitizen_validates_messages_at_commit_msg_stage(config):
    hook = hook_by_id(config, "local-commitizen")
    assert hook["stages"] == ["commit-msg"]
    assert "cz check" in hook["entry"]
    assert hook["entry"].endswith("--commit-msg-file")  # pre-commit appends the message file path


def test_pytest_runs_only_before_push(config):
    hook = hook_by_id(config, "local-pytest")
    assert hook["stages"] == ["pre-push"]


# --- Hook behaviour --------------------------------------------------------------------------


@pytest.mark.parametrize("hook_id", ["local-ty", "local-pytest"])
def test_repo_wide_hooks_do_not_receive_filenames(config, hook_id):
    assert hook_by_id(config, hook_id)["pass_filenames"] is False


@pytest.mark.parametrize("hook_id", ["local-ruff-check", "local-ruff-format"])
def test_ruff_hooks_respect_project_exclusions(config, hook_id):
    assert "--force-exclude" in hook_by_id(config, hook_id)["entry"]


def test_typos_respects_project_exclusions(config):
    assert "--force-exclude" in hook_by_id(config, "typos")["args"]


def test_direct_commits_to_main_and_master_are_blocked(config):
    args = hook_by_id(config, "no-commit-to-branch")["args"]
    protected = {args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "--branch"}
    assert {"main", "master"} <= protected


def test_line_endings_are_normalised_to_lf(config):
    assert "--fix=lf" in hook_by_id(config, "mixed-line-ending")["args"]


# --- Consistency with the baked project ------------------------------------------------------


def test_workflow_hooks_target_the_baked_workflows(project, config):
    workflows = sorted((project / ".github" / "workflows").glob("*.y*ml"))
    assert workflows, "the baked project has no GitHub workflows, so zizmor and actionlint have nothing to check"
    pattern = re.compile(hook_by_id(config, "zizmor")["files"])
    for workflow in workflows:
        assert pattern.search(workflow.relative_to(project).as_posix()), workflow.name
    assert not pattern.search("src/package/module.py")


def test_pytest_hook_has_tests_to_run(project):
    assert (project / "tests").is_dir()


def test_local_hooks_use_declared_tools(project, config):
    """Every `uv run <tool>` in a local hook must be installable in the baked project."""
    packages = declared_packages(project)
    for repo in config["repos"]:
        if repo["repo"] != "local":
            continue
        for hook in repo["hooks"]:
            parts = hook["entry"].split()
            if parts[:2] != ["uv", "run"]:
                continue
            tool = parts[2]
            assert TOOL_TO_PACKAGE.get(tool, tool) in packages, f"{hook['id']}: {tool} is not declared"


def test_pre_commit_is_a_project_dependency(project):
    assert "pre-commit" in declared_packages(project)


# --- Tools that need extra software ----------------------------------------------------------


@pytest.mark.skipif(shutil.which("pre-commit") is None, reason="pre-commit is not installed")
def test_config_passes_pre_commit_validation(project):
    result = subprocess.run(
        ["pre-commit", "validate-config", CONFIG_NAME],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(not os.environ.get("RUN_SLOW"), reason="set RUN_SLOW=1 to run (needs network)")
def test_fresh_project_passes_its_own_hooks(project):
    # Drop the outer virtualenv so uv uses the baked project's own .venv, and skip the branch guard:
    # a freshly generated project sits on main until its first feature branch.
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    env["SKIP"] = "no-commit-to-branch"

    def run(*command):
        return subprocess.run(command, cwd=project, capture_output=True, text=True, check=False, env=env)

    assert run("git", "init", "-b", "main").returncode == 0
    assert run("uv", "sync").returncode == 0
    run("git", "add", "-A")
    result = run("uv", "run", "pre-commit", "run", "--all-files")
    assert result.returncode == 0, result.stdout + result.stderr


def test_baked_text_files_end_with_one_newline_and_use_lf(project):
    problems = []
    for path in project.rglob("*"):
        relative = path.relative_to(project)
        if not path.is_file() or ".git" in relative.parts:
            continue
        raw = path.read_bytes()
        if not raw:
            continue
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            continue  # binary file
        if b"\r\n" in raw or not raw.endswith(b"\n") or raw.endswith(b"\n\n"):
            problems.append(relative.as_posix())
    assert not problems, problems
