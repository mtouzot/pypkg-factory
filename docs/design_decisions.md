# Design Decisions

This template is opinionated. Here's why it makes the choices it does.

## prek hooks, with CI as the enforcement layer

Generated projects ship with Git hooks managed by [prek](https://github.com/j178/prek), a fast drop-in replacement for [pre-commit](https://pre-commit.com/) that reads the same `.pre-commit-config.yaml`. prek is a development dependency, so `uv sync` installs it and `uv run prek install` enables the hooks.

Hooks are a convenience, not the enforcement layer. They give fast feedback before a change leaves your machine, but they can always be skipped with `--no-verify`, so nothing relies on them alone. CI is where enforcement actually happens: tests run in GitHub Actions on every pull request. `just check` runs the local quality gate without changing source files, and `just fix-and-check` applies automatic Ruff fixes before checking, so both work whether or not the hooks are installed.

The usual criticism of hooks is the cost they add to every commit, which frequent committers pay over and over, and which also shows up when an interactive rebase replays commits. That is a large part of why this template uses prek: it is built for speed, and its own documentation reports it to be about ten times faster than pre-commit. It still reads the standard configuration, so a contributor who prefers pre-commit can use it with the same file.

This repository uses the same setup for its own contributors. The `{{cookiecutter.package_name}}` template folder is excluded from its hooks, since those files are Jinja templates rather than finished code. See the [Git hooks section of CONTRIBUTING.md](https://github.com/mtouzot/pypkg-factory/blob/main/CONTRIBUTING.md#git-hooks) to set them up.

## justfile, not Makefile

[just](https://github.com/casey/just) is a command runner, not a build system. It doesn't track file timestamps or have implicit rules. `just fix-and-check` means "apply automatic fixes, then run these commands in order," which is exactly what you want for a development workflow. Makefiles can do this too, but you're fighting the tool's assumptions about build artifacts the whole time.

## ruff, not black + isort + flake8

[Ruff](https://docs.astral.sh/ruff/) replaces three tools with one. It formats (replacing black), sorts imports (replacing isort), and lints (replacing flake8 and its plugin ecosystem). Configuration is one `[tool.ruff]` section in `pyproject.toml` instead of three separate configs.

## ty, not mypy

[ty](https://docs.astral.sh/ty/) is a new type checker from the Astral team (the same people behind ruff and uv). It's fast, has all rules enabled by default, and supports watch mode (`just type-check-watch`). It's newer than mypy and the ecosystem is still catching up, but for a new project starting fresh, it's the right default.

## uv, not pip + virtualenv + pip-tools

[uv](https://docs.astral.sh/uv/) handles virtual environments, dependency resolution, locking, and Python version management in one tool. No more `python -m venv`, `pip install -r requirements-dev.txt`, `pip-compile`. Just `uv sync`.

## No tox

`uv run --python=3.12 pytest` runs tests on a specific Python version. The justfile's `testall` command runs across 3.12, 3.13, and 3.14. CI does the same in a matrix. tox was valuable when managing multiple virtualenvs was hard. uv makes it trivial.

## Zensical, not Sphinx

[Zensical](https://zensical.org/) builds on MkDocs with the Material theme. You write Markdown, not reStructuredText. API docs generate from docstrings via [mkdocstrings](https://mkdocstrings.github.io/). The docs site deploys to GitHub Pages, not Read the Docs.

## Trusted Publishers, not API tokens

PyPI publishing uses [Trusted Publishers](https://docs.pypi.org/trusted-publishers/) with OIDC. GitHub Actions proves its identity to PyPI cryptographically. No API tokens to create, rotate, or accidentally leak. Push a `v*` tag and the package ships.

## SHA-pinned actions, not version tags

Every GitHub Action is pinned by commit SHA, not by version tag like `v4`. Version tags are mutable. A compromised action could move its `v4` tag to point at malicious code, and every repo using `actions/checkout@v4` would run it on the next trigger. SHA pins are immutable. Dependabot keeps them current, with a 7-day cooldown so new releases get community vetting before they reach your repo.

## No cache in release builds

The publish workflow disables uv's built-in cache. GitHub Actions caches aren't isolated between workflows, so any workflow with code execution can write cache entries that a release workflow later restores. This is a real attack vector: in early 2026, [Cline's production releases were compromised](https://adnanthekhan.com/posts/clinejection/) through exactly this kind of cache poisoning. Building from scratch on every release costs a few extra seconds but eliminates the risk entirely.

## Built-in coverage, not codecov or coveralls

Coverage runs in CI with branch coverage, parallel mode, and cross-version combining across Python 3.12, 3.13, and 3.14. The report posts to the GitHub Actions summary. No external service to sign up for, no tokens to configure, no third-party access to your repo.

## src layout, not flat layout

Your package code lives under `src/`, not at the repo root. This prevents tests from accidentally importing local source files instead of the installed package. It's a few extra characters in import paths, but it eliminates an entire class of "works on my machine" bugs.

## Focused .gitignore, not the kitchen sink

The generated `.gitignore` covers what a Python package actually produces: `__pycache__`, `.venv`, `dist/`, `*.egg-info`, coverage files, and docs build output. GitHub's default Python `.gitignore` is 200+ lines of entries for tools you might never use.
