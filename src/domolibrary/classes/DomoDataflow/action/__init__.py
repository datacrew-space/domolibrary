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
    from domolibrary.classes.DomoDataflow.action.base import DomoDataflow_Action_Base
    from domolibrary.classes.DomoDataflow.action.datasets import (
        DomoDataflow_Action_LoadFromVault,
    )
    from domolibrary.classes.DomoDataflow.action.utility import DomoDataflow_Action_SQL

    # Create typed action from API response dict (polymorphic dispatch on base)
    action = DomoDataflow_Action_Base.from_dict(raw_action_dict)

    # Or use the manager to create + append in one call
    new_action = defn.Actions.add_action(new_action_dict)

    # Type-check the result
    if isinstance(action, DomoDataflow_Action_SQL):
        print(f"SQL: {action.sql}")
"""
