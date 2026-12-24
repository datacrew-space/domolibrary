from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from .agents.code_analyzer_agent import run_code_analysis
from .agents.pattern_matcher_agent import run_pattern_matching
from .agents.recommendation_agent import run_recommendations
from .errors import ScriptAnalysisError
from .models import PythonAnalysisState


def compile_script_analyzer_graph() -> CompiledStateGraph:
    """Compile the LangGraph workflow for script analysis.

    Returns:
        The compiled graph.
    """
    workflow = StateGraph(PythonAnalysisState)

    workflow.add_node("code_analyzer", run_code_analysis)
    workflow.add_node("pattern_matcher", run_pattern_matching)
    workflow.add_node("recommendations", run_recommendations)

    workflow.add_edge(START, "code_analyzer")
    workflow.add_edge("code_analyzer", "pattern_matcher")
    workflow.add_edge("pattern_matcher", "recommendations")
    workflow.add_edge("recommendations", END)

    return workflow.compile()


def run_workflow(script: str) -> dict[str, Any]:
    """Run the compiled workflow against a Python script and return output state.

    Args:
        script: Python source text to analyse.

    Returns:
        The final graph state as a plain dict.

    Raises:
        ScriptAnalysisError: If a graph node raises ``SyntaxError`` or
            ``ValueError``; the original error is chained. Any other error
            propagates unwrapped.
    """
    graph = compile_script_analyzer_graph()
    initial: PythonAnalysisState = {"python_script": script}
    try:
        result = graph.invoke(initial)
    except (SyntaxError, ValueError) as exc:
        raise ScriptAnalysisError(
            message="Script analyzer graph failed",
            exception=exc,
            function_name="run_workflow",
        ) from exc
    return dict(result)
