"""Tests for README author attribution rendering."""


def test_readme_created_by_without_website(cookies):
    """With no author_website, name links to GitHub profile."""
    result = cookies.bake(
        extra_context={
            "package_name": "attr-test",
            "full_name": "Martin TOUZOT",
            "github_username": "mtouzot",
            "pypi_username": "mtouzot",
            "author_website": "",
        },
    )
    assert result.exit_code == 0
    readme = (result.project_path / "README.md").read_text()

    # Name links to GitHub when no website provided
    assert "[Martin TOUZOT](https://github.com/mtouzot)" in readme

    # GitHub repo link in navigation line
    assert "[GitHub](https://github.com/mtouzot/attr-test/)" in readme

    # GitHub profile should NOT appear in Created by (name already links there)
    created_by = [line for line in readme.splitlines() if "Created by" in line][0]
    assert "[@mtouzot](https://github.com/mtouzot)" not in created_by

    # PyPI profile appears in Created by line
    assert "[@mtouzot](https://pypi.org/user/mtouzot/)" in created_by


def test_readme_created_by_with_website(cookies):
    """With author_website set, name links to website and GitHub gets a sub-bullet."""
    result = cookies.bake(
        extra_context={
            "package_name": "attr-test-site",
            "full_name": "Martin TOUZOT",
            "github_username": "mtouzot",
            "author_website": "https://audrey.feldroy.com",
        },
    )
    assert result.exit_code == 0
    readme = (result.project_path / "README.md").read_text()

    # Name links to the website
    assert "[Martin TOUZOT](https://audrey.feldroy.com)" in readme

    # GitHub profile appears in Created by line (separate from the repo link bullet)
    created_by = [line for line in readme.splitlines() if "Created by" in line][0]
    assert "[@mtouzot](https://github.com/mtouzot)" in created_by


def test_readme_no_duplicate_links(cookies):
    """Links should appear in the top section only, not repeated in Author section."""
    result = cookies.bake(
        extra_context={
            "package_name": "dedup-test",
            "full_name": "Martin TOUZOT",
            "github_username": "mtouzot",
        },
    )
    assert result.exit_code == 0
    readme = (result.project_path / "README.md").read_text()

    lines = readme.split("\n")
    author_idx = next(i for i, line in enumerate(lines) if line.strip() == "## Author")
    author_section = "\n".join(lines[author_idx:])

    # Author section has the prose line but no link bullets
    assert "Martin TOUZOT" in author_section
    assert "* " not in author_section.split("Built with")[0].split("## Author")[1]
