# Tutorial

By the end of this tutorial, you'll have a Python package with a working CLI, a live documentation site, and CI that tests, lints, type-checks, and publishes to PyPI. The whole thing takes about 15 minutes.

## Prerequisites

- Python 3.12 or higher
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [just](https://github.com/casey/just#installation) (task runner)
- [git](https://git-scm.com/)
- [gh](https://cli.github.com/) (GitHub CLI, if you want automatic repo setup)
- A [GitHub account](https://github.com/)
- A [PyPI account](https://pypi.org/) (when you're ready to publish)

## Step 1: Generate your package

```bash
uvx pypkg-factory
```

You'll be prompted for some values. See [Prompts](prompts.md) for details on each one.

```
[1/12] full_name (Jane DOE): Your Name
[2/12] email (jdoe@example.com): you@example.com
[3/12] github_username (jdoe): your-github-username
[4/12] github_repo_owner (your-github-username):
[5/12] project_name (Python Boilerplate): My Package
[6/12] package_name (My-Package): my-package
[7/12] import_name (my_package):
[8/12] project_short_description (...): A short description of your package.
[9/12] pypi_username (your-github-username):
[10/12] author_website (https://duckduckgo.com/): https://example.com
[11/12] first_version (0.1.0):
[12/12] open_source_license (MIT): MIT
```

GitHub setup is optional and defaults to no. If you opt in, repository
visibility defaults to private and the generator shows every action before
making changes:

```
Set up a GitHub repository now? [y/N]: y
Repository visibility [private/public] (private): public
Enable GitHub Pages? [Y/n]:

GitHub setup plan:
  - create https://github.com/your-username/my-package as a public repository
  - initialize Git and create the first commit
  - enable GitHub Pages (publishes a website)
  - enable the documentation deployment workflow
  - create the pypi environment
  - push main over SSH

Continue? [y/N]: y
Git initialized with first commit
GitHub repository created: https://github.com/your-username/my-package
GitHub Pages enabled for your-username/my-package
Documentation deployment workflow enabled for your-username/my-package
GitHub environment 'pypi' created for your-username/my-package
Pushed to https://github.com/your-username/my-package

To publish to PyPI, add a pending publisher at:
https://pypi.org/manage/account/publishing/
...

Your Python package project has been created successfully!
```

The transport in the plan follows `gh`'s `git_protocol` setting, so it may say
SSH or HTTPS. CI runs automatically on push. Check the Actions tab and you
should see it pass: linting, type checking, and tests across three Python
versions. Your docs site will be live at
`https://your-username.github.io/my-package/` within a couple of minutes.

Pressing Enter at the first GitHub question generates the project locally
without creating a repository or Git commit. If you opt in but `gh` is
unavailable, unauthenticated, or another requested action fails, the command
exits nonzero and keeps the generated directory so you can inspect or recover
the partial setup.

For a private repository, Pages defaults to off. GitHub Pages can publish a
public website even when its repository is private, and Pages for a private
repository may require a paid plan. The interactive flow explains this and
requires a separate opt-in before enabling Pages. If you leave Pages off, the
documentation deployment workflow stays paused rather than failing on the
first push; local docs preview and builds still work.

For non-interactive automation, make the opt-in explicit:

```bash
uvx pypkg-factory --no-input --github private \
    full_name="Your Name" \
    email="you@example.com" \
    github_username=yourhandle \
    author_website="" \
    project_name="My Package" \
    package_name=my-package
```

Use `--github public` when automation should also enable Pages and
documentation deployment.

## Step 2: Look around

```bash
cd my-package
```

Here's what you got:

| Path | What it does |
|---|---|
| `src/my_package/` | Your Python package code |
| `src/my_package/cli.py` | Typer CLI (run with `uv run my-package`) |
| `src/my_package/utils.py` | Placeholder for utility functions (rename or delete) |
| `src/my_package/py.typed` | Marker that tells tools your package has type annotations |
| `tests/` | pytest test suite |
| `docs/` | Documentation source (builds with Zensical) |
| `justfile` | Task runner commands (run `just list` to see them all) |
| `.pre-commit-config.yaml` | Git hooks, run by [prek](https://github.com/j178/prek) |
| `.github/workflows/` | CI, PyPI publishing, and docs deployment |
| `pyproject.toml` | Package metadata, dependencies, and tool configuration |

The project uses a `src` layout, meaning your package code lives under `src/` rather than at the root. This prevents accidentally importing local code during testing.

## Step 3: Install and verify

```bash
uv sync
uv run prek install
just fix-and-check
```

`uv sync` installs your dependencies, including the development tools such as [prek](https://github.com/j178/prek). `uv run prek install` enables the Git hooks for this clone, so they run when you commit. See [Project Structure](project_structure.md#git-hooks) for what they do.

`just fix-and-check` applies Ruff's automatic formatting and lint fixes, then runs the local quality gate: formatting and lint checks, ty, and tests on Python 3.14. Use `just check` when you only want read-only verification; use `just testall` for the local Python 3.12, 3.13, and 3.14 test matrix.

Try the CLI:

```bash
uv run my-package
uv run my-package --help
```

You can also run it as a module: `uv run python -m my_package`.

Run `just list` to see all available commands.

## Step 4: Preview docs locally

```bash
just docs-serve
```

This starts a local server at http://localhost:8000 with live reload. Edit a doc, save, and watch it update. The API reference page auto-generates documentation from your docstrings.

## Step 5: Write some code

Open `src/my_package/utils.py` and replace the placeholder:

```python
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b
```

Add a test in `tests/test_my_package.py`:

```python
from my_package.utils import add


def test_add():
    assert add(1, 2) == 3
```

Run `just check` to verify everything still passes without changing your files. Then commit with a [Conventional Commits](https://www.conventionalcommits.org/) message and push your changes:

```bash
git add .
git commit -m "feat: add the add function"
git push
```

The hooks run when you commit. If one of them fixes a file, review the change, `git add` it, and commit again. Watch CI confirm the full Python-version matrix on GitHub too.

## Step 6: Set up PyPI publishing

If you opted into GitHub setup, the post-generation hook printed the URL and
form values you need:

```
To publish to PyPI, add a pending publisher at:
https://pypi.org/manage/account/publishing/

Fill in these values:
  PyPI project name:  my-package
  Owner:              your-username
  Repository:         my-package
  Workflow:           publish.yml
  Environment:        pypi

Then release with:
  just release
```

Go to that URL, fill in those values, and you're done. This uses OIDC (Trusted Publishers) so there are no API tokens to manage. See the [PyPI Release Checklist](pypi_release_checklist.md) for more details.

## Step 7: Release

As you work, record user-visible changes in `CHANGELOG/unreleased.md`. When
you are ready to release, bump the version and commit it first:

```bash
uv version <version>        # or: uv version --bump minor
git add pyproject.toml uv.lock
git commit -m "chore: bump version to <version>"

just release
```

`just release` finalizes the unreleased notes, commits and pushes that notes
commit, creates the `v<version>` tag and GitHub Release, and then GitHub Actions
builds, signs with Sigstore, and publishes to PyPI automatically. Check the
Actions tab to confirm.
