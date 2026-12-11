"""DomoVariable package — typed access to Domo dashboard variables.

A variable is a function template with ``variable=True`` (shares Domo's Functions
API with beast modes). See ``core.py`` for the entity and search manager.
"""

from __future__ import annotations

from .core import DomoVariable, DomoVariables

__all__ = ["DomoVariable", "DomoVariables"]
