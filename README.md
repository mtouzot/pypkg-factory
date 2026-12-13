# PyPkg Factory

[![PyPI version](https://img.shields.io/pypi/v/pypkg-factory.svg)](https://pypi.org/project/pypkg-factory/)
[![Python versions](https://img.shields.io/pypi/pyversions/pypkg-factory.svg)](https://pypi.org/project/pypkg-factory/)
[![PyPI downloads](https://static.pepy.tech/badge/pypkg-factory/month)](https://pepy.tech/projects/pypkg-factory)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/mtouzot/pypkg-factory/blob/main/LICENSE)

[Cookiecutter](https://github.com/cookiecutter/cookiecutter) template for a Python package with production-ready CI and automated PyPI publishing.

- [GitHub](https://github.com/mtouzot/pypkg-factory/) | [PyPI](https://pypi.org/project/pypkg-factory/) | [Documentation](https://mtouzot.github.io/pypkg-factory/)
- Created by [Martin TOUZOT](https://mtouzot.github.io/) | GitHub [@mtouzot](https://github.com/mtouzot) | PyPI [@mtouzot](https://pypi.org/user/mtouzot/)
- MIT License for this template. Generated projects use the license you choose, MIT by default ([details](#choose-a-license))

## What you get

### Tooling

| Category        | Tool                                                                                | Notes                                                                                    |
| --------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Package manager | [uv](https://docs.astral.sh/uv/)                                                    | Fast, handles venvs automatically                                                        |
| Task runner     | [just](https://github.com/casey/just)                                               | `just fix` applies safe fixes, `just check` verifies, and `just fix-and-check` does both |
| Git hooks       | [prek](https://github.com/j178/prek)                                                | Drop-in for pre-commit; `uv run prek install` enables the hooks from `.pre-commit-config.yaml` |
| Commit messages | [Commitizen](https://commitizen-tools.github.io/commitizen/)                        | Conventional Commits, configured in `pyproject.toml`                                     |
| Linting         | [ruff](https://docs.astral.sh/ruff/)                                                | Format + lint in one tool                                                                |
| Type checking   | [ty](https://docs.astral.sh/ty/)                                                    | All rules enabled, watch mode with `just type-check-watch`                               |
| Testing         | [pytest](https://docs.pytest.org/)                                                  | `just check` tests Python 3.14; `just testall` and CI cover 3.12, 3.13, and 3.14         |
| CLI framework   | [Typer](https://typer.tiangolo.com/)                                                | Entry point + `__main__.py` included                                                     |
| Docs            | [Zensical](https://zensical.org/) + [mkdocstrings](https://mkdocstrings.github.io/) | GitHub Pages deployment, API docs from docstrings                                        |

### CI/CD (GitHub Actions, [security-hardened](https://mtouzot.github.io/pypkg-factory/github_actions/))

| Workflow       | Trigger           | What happens                                                                                                                                             |
| -------------- | ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **CI**         | Push to main, PRs | Lint, type check, test across 3 Python versions                                                                                                          |
| **Publish**    | `v*` tag          | Build, [Sigstore](https://docs.pypi.org/attestations/) attestation, PyPI via [Trusted Publishers](https://docs.pypi.org/trusted-publishers/) (no tokens) |
| **Docs**       | Push to main      | Build and deploy to GitHub Pages                                                                                                                         |
| **Dependabot** | Weekly            | PRs to update Python dependencies and SHA-pinned actions                                                                                                 |

All actions are pinned by SHA, run with minimal permissions, and do not persist credentials.

### Git hooks

Generated projects include [prek](https://github.com/j178/prek) hooks, a fast drop-in replacement for [pre-commit](https://pre-commit.com/) that reads the standard `.pre-commit-config.yaml`. prek is a development dependency, so `uv sync` installs it, and `uv run prek install` enables the hooks. Hooks give fast local feedback; CI remains the enforcement layer, and `just check` runs the same quality gate without modifying files. See the *Design Decisions* page of the [documentation](https://mtouzot.github.io/pypkg-factory/) for the reasoning.

## Quickstart

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```bash
uvx pypkg-factory
```

You'll be prompted for your package name, GitHub username, and a few other values ([full list](https://mtouzot.github.io/pypkg-factory/prompts/)). Follow the [tutorial](https://mtouzot.github.io/pypkg-factory/tutorial/) to generate, verify, and release your package.

The generated project uses [just](https://github.com/casey/just) as its task runner, so [install it](https://github.com/casey/just#installation) to run `just check` and friends.

**Using cookiecutter directly**

```bash
uvx cookiecutter --keep-project-on-failure gh:mtouzot/pypkg-factory
```

**Without uv**

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install cookiecutter
cookiecutter --keep-project-on-failure gh:mtouzot/pypkg-factory
```

## Override template variables

Pass `key=value` arguments to prefill prompts, or add `--no-input` for automation:

```bash
uvx pypkg-factory full_name="Your Name"
uvx pypkg-factory --no-input full_name="Your Name"
```

See [Template prompts and command-line options](https://mtouzot.github.io/pypkg-factory/prompts/) for all variables, defaults, and automation options.

## Choose a license

Generated projects use the MIT license by default. Set `open_source_license` to any non-deprecated [SPDX license identifier](https://spdx.org/licenses/) to pick another one:

```bash
uvx pypkg-factory open_source_license=Apache-2.0
uvx pypkg-factory --no-input open_source_license=ISC full_name="Your Name"
```

- The identifier is normalized (`apache-2.0` becomes `Apache-2.0`) and checked against the SPDX license list. Unknown and deprecated identifiers are refused, for example `GPL-3.0`: use `GPL-3.0-only` or `GPL-3.0-or-later` instead.
- `MIT` is built into the template and works offline, with your name and the current year filled in. Any other license text is downloaded when the project is generated, from the [GitHub licenses API](https://docs.github.com/en/rest/licenses/licenses), with the [SPDX license list](https://github.com/spdx/license-list-data) as a fallback, so it needs network access. If the download fails, the command exits nonzero and keeps the generated directory, without a LICENSE file.
- The license is written to `LICENSE` and to the `license` field of `pyproject.toml` as an SPDX expression ([PEP 639](https://peps.python.org/pep-0639/)).

PyPkg Factory only sets up the files. Choosing a license is a legal decision, so check that it fits your project.

## Documentation

**[mtouzot.github.io/pypkg-factory](https://mtouzot.github.io/pypkg-factory/)**

- [Tutorial](https://mtouzot.github.io/pypkg-factory/tutorial/) - from generation to first PyPI release
- [Project Structure](https://mtouzot.github.io/pypkg-factory/project_structure/) - what's in the generated project
- [GitHub Actions](https://mtouzot.github.io/pypkg-factory/github_actions/) - CI, publish, docs deployment, security hardening
- [Prompts](https://mtouzot.github.io/pypkg-factory/prompts/) - what each prompt means
- [Troubleshooting](https://mtouzot.github.io/pypkg-factory/troubleshooting/)

## Alternatives

This template is opinionated. If it doesn't fit:

- Start from the upstream [Cookiecutter PyPackage](https://github.com/audreyfeldroy/cookiecutter-pypackage) template
- Browse the [fork network](https://github.com/mtouzot/pypkg-factory/network/members) for variants
- [Create your own](https://github.com/cookiecutter/cookiecutter) template from scratch

## Contributing

Pull requests are welcome if they're small, atomic, and improve the template. See [CONTRIBUTING.md](https://github.com/mtouzot/pypkg-factory/blob/main/CONTRIBUTING.md), and [SECURITY.md](https://github.com/mtouzot/pypkg-factory/blob/main/SECURITY.md) for reporting vulnerabilities.

Like the projects it generates, this repository uses Git hooks managed by [prek](https://github.com/j178/prek), a drop-in replacement for [pre-commit](https://pre-commit.com/) installed as a dev dependency. After `uv sync`, install them once with `uv run prek install`, and use [Conventional Commits](https://www.conventionalcommits.org/) messages on a branch (commits directly on `main` are blocked). The [Git hooks section of CONTRIBUTING.md](https://github.com/mtouzot/pypkg-factory/blob/main/CONTRIBUTING.md#git-hooks) has the details.

## Credits

PyPkg Factory is a fork of [Cookiecutter PyPackage](https://github.com/audreyfeldroy/cookiecutter-pypackage) by [Audrey M. Roy Greenfeld](https://audrey.feldroy.com/q).
