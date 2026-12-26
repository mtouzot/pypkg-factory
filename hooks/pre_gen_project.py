import json
import keyword
import re
import sys

PROJECT_NAME_REGEX = r"[a-zA-Z][a-zA-Z0-9]*(?:[ -][a-zA-Z0-9]+)*"
PACKAGE_NAME_REGEX = r"[a-zA-Z][a-zA-Z0-9]*(?:-[a-zA-Z0-9]+)*"

project_name = json.loads(
    r"""
    {{ cookiecutter.project_name | tojson }}
""".strip()
)
package_name = json.loads(
    r"""
    {{ cookiecutter.package_name | tojson }}
""".strip()
)
import_name = json.loads(
    r"""
    {{ cookiecutter.import_name | tojson }}
""".strip()
)

if not re.fullmatch(PROJECT_NAME_REGEX, project_name):
    print(
        f"ERROR: The project name '{project_name}' is invalid. "
        "Use letters, digits and single spaces or hyphens between words.",
        flush=True,
    )
    sys.exit(1)

if not re.fullmatch(PACKAGE_NAME_REGEX, package_name):
    print(
        f"ERROR: The package name '{package_name}' is invalid. Use letters, digits and single hyphens between words.",
        flush=True,
    )
    sys.exit(1)

if not import_name.isidentifier() or keyword.iskeyword(import_name):
    print(
        f"ERROR: The import name '{import_name}' is not a valid Python identifier. "
        "Use underscores instead of hyphens and avoid Python keywords.",
        flush=True,
    )
    sys.exit(1)
