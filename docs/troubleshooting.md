# Troubleshooting

> **Note:** Can you help improve this file? [Edit this file](https://github.com/mtouzot/pypkg-factory/blob/main/docs/troubleshooting.md) and submit a pull request with your improvements!

## `just: command not found`

[just](https://github.com/casey/just#installation) is the task runner used by the generated project. It needs to be installed separately from uv. On macOS: `brew install just`. See the [just installation docs](https://github.com/casey/just#installation) for other platforms.

## Docs site shows 404

Make sure GitHub Pages is configured to deploy from **GitHub Actions** (not a
branch). Go to your repo's Settings > Pages and set the source to **GitHub
Actions**. Then enable the generated deployment workflow:

```bash
gh variable set DOCS_DEPLOYMENT_ENABLED --repo OWNER/REPOSITORY --body true
```

Push to `main` or go to Actions, find the "Documentation" workflow, and run it
manually.

## Release didn't publish to PyPI

The most common causes:

- **Trusted Publisher not configured.** You need to register your repo as a trusted publisher on PyPI before the first release. See the [PyPI Release Checklist](pypi_release_checklist.md).
- **`pypi` environment not created.** The post-generation hook attempts this
  only when you opt into GitHub setup. Go to Settings > Environments and create
  an environment named `pypi`.
- **Tag format wrong.** Tags must match `v*` (e.g., `v0.1.0`). The `just release` command handles this for you.

If `just release` reports that a tag or GitHub Release already exists, inspect
the existing tag and release before retrying. The release script can resume a
failed tag push or GitHub Release creation when the tag still points to the
current `HEAD`.

If you got the Trusted Publisher configuration wrong, you can delete it on PyPI and create it again.

## Type checker reports errors

[ty](https://docs.astral.sh/ty/) runs with all rules enabled as errors by default. If you see errors from third-party library types, you can relax specific rules in `pyproject.toml`:

```toml
[tool.ty]
rules.TY015 = "warn"  # Change from error to warning
```

See the [ty documentation](https://docs.astral.sh/ty/) for the full list of rules.

## A commit is rejected by a hook

The project's Git hooks run when you commit. Depending on which hook stopped the commit:

- **A hook modified files** (formatting, line endings, Ruff fixes). Nothing is lost. Review the changes with `git diff`, `git add` the fixed files, and run the same `git commit` again.
- **The commit message is rejected.** Messages follow the [Conventional Commits](https://www.conventionalcommits.org/) format, for example `fix: handle empty input` or `docs: update the tutorial`. Correct the message and commit again.
- **A hook fails on a file you didn't touch.** Run `uv run prek run --all-files` to see the state of the whole repository, fix what it reports, then retry.

If you really need to commit anyway, `git commit --no-verify` skips the hooks for that one commit. CI still runs on your pull request, so a change that fails the checks will not merge cleanly.

## Hooks don't run

Git hooks are installed per clone, not stored in the repository. After cloning or generating a project, run:

```bash
uv sync
uv run prek install
```

If `prek: command not found`, prefix it with `uv run` as above, since prek is installed in the project's environment rather than globally. If you deleted `.venv` after installing the hooks, run `uv sync` and `uv run prek install` again.

## Windows issues

- Some people have reported issues using git bash. Try using the Command Terminal instead.
- If you run into environment issues, make sure [uv](https://docs.astral.sh/uv/) is installed and run `uv sync` from your project directory. uv handles virtual environments automatically.
