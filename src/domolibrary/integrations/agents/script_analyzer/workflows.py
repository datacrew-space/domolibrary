from __future__ import annotations

from typing import Any

from .errors import ScriptAnalysisError
from .script_analyzer_graph import run_workflow

__all__ = ["ScriptAnalysisError", "analyze_python_script"]


def analyze_python_script(script: str) -> dict[str, Any]:
    """Analyze a Python script and return Magic ETL tile recommendations.

    Runs the LangGraph pipeline (code analysis, pattern matching, recommendations).
    There is no fallback: a failure in the graph is raised, not replaced by a
    different result shape.

    Args:
        script: Python source text to analyse.

    Returns:
        The final graph state, including `operations`, `suggestions`, `notes` and
        `recommendations`.

    Raises:
        ScriptAnalysisError: If the graph raises ``SyntaxError`` or ``ValueError``.
    """
    return run_workflow(script)
