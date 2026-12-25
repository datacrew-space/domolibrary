"""The names the package depends on: `cl` on PyPI is an unrelated project."""

import re
import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _dependency_names() -> set[str]:
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    requirements = list(project["dependencies"])
    for extra in project["optional-dependencies"].values():
        requirements += extra
    return {
        re.split(r"[^A-Za-z0-9._-]", item.strip(), maxsplit=1)[0].lower()
        for item in requirements
    }


def test_the_logger_is_crew_logger_and_never_cl():
    names = _dependency_names()
    assert "crew-logger" in names
    assert "cl" not in names
