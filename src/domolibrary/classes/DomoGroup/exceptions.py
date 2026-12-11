"""Class-layer exceptions for DomoGroup scripting APIs."""

from ...base.exceptions import ClassError

__all__ = [
    "DomoGroupError",
]


class DomoGroupError(ClassError):
    """Base group class exception for scripting callers."""
