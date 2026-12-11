"""Errors raised by the script analyzer."""

from __future__ import annotations

from ....base.exceptions import DomoError

__all__ = ["MissingExtraError", "ScriptAnalysisError"]


class ScriptAnalysisError(DomoError):
    """The script analyzer graph failed while analysing a script.

    Raised with the original exception chained as `__cause__`, so a failure in any
    graph node reaches the caller instead of being replaced by a different result.
    """


class MissingExtraError(ImportError):
    """An optional extra the script analyzer needs is not installed.

    Args:
        extra: Name of the pyproject extra that provides the dependency.
        package: Name of the missing import.
    """

    def __init__(self, extra: str, package: str):
        self.extra = extra
        self.package = package
        super().__init__(
            f"{package} is not installed; the script analyzer needs the optional "
            f"'{extra}' extra: install 'domolibrary[{extra}]' from the private index "
            f'(see https://github.com/datacrew-space/domolibrary "Optional extras")'
        )
