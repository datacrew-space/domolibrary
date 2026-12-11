"""
DomoObjective Package

Class-based approach for interacting with Domo Goals (Objectives), key
results, and objective tags.

Modules:
    core: DomoObjective entity and DomoObjectives manager
    key_result: DomoKeyResult and DomoKeyResults sub-entity
    tag: DomoObjectiveTag and DomoObjectiveTags sub-entity
"""

from .core import DomoObjective, DomoObjective_NoMatchError, DomoObjectives
from .key_result import DomoKeyResult, DomoKeyResults
from .tag import DomoObjectiveTag, DomoObjectiveTags

__all__ = [
    "DomoKeyResult",
    "DomoKeyResults",
    "DomoObjective",
    "DomoObjectiveTag",
    "DomoObjectiveTags",
    "DomoObjective_NoMatchError",
    "DomoObjectives",
]
