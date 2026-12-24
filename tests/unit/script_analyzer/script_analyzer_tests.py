import importlib
import importlib.util

import pytest

from domolibrary.integrations.agents import script_analyzer
from domolibrary.integrations.agents.script_analyzer import script_analyzer_graph
from domolibrary.integrations.agents.script_analyzer.errors import (
    MissingExtraError,
    ScriptAnalysisError,
)
from domolibrary.integrations.agents.script_analyzer.workflows import (
    analyze_python_script,
)

SAMPLE_SCRIPT = """
from domomagic import *
import pandas as pd

input1 = read_dataframe('Engine Services')

def extract_full_name(email):
    if isinstance(email, str) and '@' in email:
        local_part = email.split('@')[0]
        name_parts = local_part.split('.')
        name_parts = [part.capitalize() for part in name_parts]
        full_name = ' '.join(name_parts)
        return full_name
    else:
        return ''

input1['director_name'] = input1['director'].apply(extract_full_name)
input1['manager_name'] = input1['manager'].apply(extract_full_name)

write_dataframe(input1)
"""


@pytest.mark.asyncio
async def test_script_analyzer_basic_mapping():
    result = analyze_python_script(SAMPLE_SCRIPT)
    recs = result.get("recommendations", [])
    # Expect SplitColumnAction and TextFormatting suggestions
    action_types = {r.get("action_type") for r in recs}
    assert "SplitColumnAction" in action_types
    assert "TextFormatting" in action_types


def test_graph_path_runs_and_returns_graph_state():
    """The LangGraph pipeline itself runs; the graph state carries the original script."""
    result = script_analyzer_graph.run_workflow(SAMPLE_SCRIPT)
    assert result["python_script"] == SAMPLE_SCRIPT
    assert result["recommendations"]


def test_graph_node_failure_bubbles_as_named_error_with_cause(monkeypatch):
    """A node that raises surfaces as ScriptAnalysisError, not a fallback result."""

    def boom(state):
        raise ValueError("node broke")

    monkeypatch.setattr(script_analyzer_graph, "run_code_analysis", boom)
    with pytest.raises(ScriptAnalysisError) as err:
        analyze_python_script(SAMPLE_SCRIPT)
    assert isinstance(err.value.__cause__, ValueError)


def test_invalid_python_raises_the_named_error():
    with pytest.raises(ScriptAnalysisError) as err:
        script_analyzer_graph.run_workflow("def broken(:")
    assert isinstance(err.value.__cause__, SyntaxError)


def test_unexpected_graph_error_propagates(monkeypatch):
    def boom(state):
        raise RuntimeError("a bug")

    monkeypatch.setattr(script_analyzer_graph, "run_code_analysis", boom)
    with pytest.raises(RuntimeError, match="a bug"):
        script_analyzer_graph.run_workflow(SAMPLE_SCRIPT)


def test_missing_analysis_extra_raises_a_descriptive_error(monkeypatch):
    """Without langgraph, importing the subpackage names the extra to install."""
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    try:
        with pytest.raises(MissingExtraError, match=r"domolibrary\[analysis\]"):
            importlib.reload(script_analyzer)
    finally:
        monkeypatch.undo()
        importlib.reload(script_analyzer)
