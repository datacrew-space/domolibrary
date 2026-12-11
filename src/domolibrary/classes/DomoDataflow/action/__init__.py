"""
DomoDataflow Action Types

This module provides a registration pattern for Magic ETL v2 action types.
Action classes are organized by their category in the Domo ETL UI sidebar.

The folder structure matches Domo's UI categories:
- datasets: Input/Output actions (LoadFromVault, PublishToVault, etc.)
- utility: General utility actions (SQL, SelectValues, Constant, etc.)
- filter: Filter and data cleaning (Filter, Unique)
- text: Text manipulation (ConcatFields, ReplaceString, etc.)
- dates_numbers: Date and numeric calculations
- combine: Joining and combining data (MergeJoin, UnionAll, SplitJoin)
- aggregate: Aggregation actions (GroupBy, WindowAction)
- pivot: Pivot and unpivot operations
- scripting: Custom code execution (PythonEngine)
- data_science: ML and data science (MLInferenceAction, UserDefined)
- ai_services: AI-powered actions (TextGeneration)

Usage:
    from domolibrary.classes.DomoDataflow.action import (
        DomoDataflow_Action_Base,
        DomoDataflow_Action_LoadFromVault,
        DomoDataflow_Action_SQL,
    )

    # Create typed action from API response dict (polymorphic dispatch on base)
    action = DomoDataflow_Action_Base.from_dict(raw_action_dict)

    # Or use the manager to create + append in one call
    new_action = defn.Actions.add_action(new_action_dict)

    # Type-check the result
    if isinstance(action, DomoDataflow_Action_SQL):
        print(f"SQL: {action.sql}")
"""

from __future__ import annotations

# Aggregate actions
from .aggregate import (
    DomoDataflow_Action_GroupBy,
    DomoDataflow_Action_WindowAction,
)

# AI services actions
from .ai_services import DomoDataflow_Action_TextGeneration

# Base classes and decorator
from .base import (
    DomoDataflow_Action_Base,
    DomoDataflow_Action_Unknown,
    register_action_type,
)

# Combine data actions
from .combine import (
    DomoDataflow_Action_MergeJoin,
    DomoDataflow_Action_SplitJoin,
    DomoDataflow_Action_UnionAll,
)

# Data science actions
from .data_science import (
    DomoDataflow_Action_MLInferenceAction,
    DomoDataflow_Action_UserDefined,
)

# Dataset actions (Input/Output)
from .datasets import (
    DomoDataflow_Action_GenerateTable,
    DomoDataflow_Action_LoadFromVault,
    DomoDataflow_Action_PublishToVault,
    DomoDataflow_Action_PublishToWriteback,
)

# Date and number actions
from .dates_numbers import (
    DomoDataflow_Action_DateCalculator,
    DomoDataflow_Action_NumericCalculator,
)

# Filter actions
from .filter import (
    DomoDataflow_Action_Filter,
    DomoDataflow_Action_Unique,
)

# Manager class (for dataflow actions collection management)
from .manager import DomoDataflow_Actions

# Pivot actions
from .pivot import (
    DomoDataflow_Action_Denormalizer,
    DomoDataflow_Action_NormalizeAll,
    DomoDataflow_Action_Normalizer,
)

# Result class (for execution history)
from .result import DomoDataflow_ActionResult

# Scripting actions
from .scripting import DomoDataflow_Action_PythonEngine

# Text actions
from .text import (
    DomoDataflow_Action_ConcatFields,
    DomoDataflow_Action_ReplaceString,
    DomoDataflow_Action_SplitColumn,
    DomoDataflow_Action_TextFormatting,
)

# Utility actions
from .utility import (
    DomoDataflow_Action_Constant,
    DomoDataflow_Action_ExpressionEvaluator,
    DomoDataflow_Action_Metadata,
    DomoDataflow_Action_SelectValues,
    DomoDataflow_Action_SetValueField,
    DomoDataflow_Action_SQL,
    DomoDataflow_Action_ValueMapper,
)

__all__ = [
    "DomoDataflow_ActionResult",
    # Base classes
    "DomoDataflow_Action_Base",
    # Text action types
    "DomoDataflow_Action_ConcatFields",
    "DomoDataflow_Action_Constant",
    # Date and number action types
    "DomoDataflow_Action_DateCalculator",
    "DomoDataflow_Action_Denormalizer",
    "DomoDataflow_Action_ExpressionEvaluator",
    # Filter action types
    "DomoDataflow_Action_Filter",
    "DomoDataflow_Action_GenerateTable",
    # Aggregate action types
    "DomoDataflow_Action_GroupBy",
    # Input/Output action types
    "DomoDataflow_Action_LoadFromVault",
    "DomoDataflow_Action_MLInferenceAction",
    # Combine data action types
    "DomoDataflow_Action_MergeJoin",
    "DomoDataflow_Action_Metadata",
    "DomoDataflow_Action_NormalizeAll",
    # Pivot action types
    "DomoDataflow_Action_Normalizer",
    "DomoDataflow_Action_NumericCalculator",
    "DomoDataflow_Action_PublishToVault",
    "DomoDataflow_Action_PublishToWriteback",
    # Scripting action types
    "DomoDataflow_Action_PythonEngine",
    "DomoDataflow_Action_ReplaceString",
    # Utility action types
    "DomoDataflow_Action_SQL",
    "DomoDataflow_Action_SelectValues",
    "DomoDataflow_Action_SetValueField",
    "DomoDataflow_Action_SplitColumn",
    "DomoDataflow_Action_SplitJoin",
    "DomoDataflow_Action_TextFormatting",
    # AI services action types
    "DomoDataflow_Action_TextGeneration",
    "DomoDataflow_Action_UnionAll",
    "DomoDataflow_Action_Unique",
    "DomoDataflow_Action_Unknown",
    # Data science action types
    "DomoDataflow_Action_UserDefined",
    "DomoDataflow_Action_ValueMapper",
    "DomoDataflow_Action_WindowAction",
    # Manager class
    "DomoDataflow_Actions",
    # Decorator (imported by action submodules at class-definition time)
    "register_action_type",
]
