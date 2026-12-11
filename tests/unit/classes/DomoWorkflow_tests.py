"""Smoke tests for the DomoWorkflow class hierarchy (tiles, definition, version)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from domolibrary.classes.DomoWorkflow import DomoWorkflow
from domolibrary.classes.DomoWorkflow.core import DomoWorkflow_DeployedVersionError
from domolibrary.classes.DomoWorkflow.definition import DomoWorkflow_Definition
from domolibrary.classes.DomoWorkflow.design import DomoWorkflow_Design
from domolibrary.classes.DomoWorkflow.parameter import DomoWorkflow_Parameter
from domolibrary.classes.DomoWorkflow.tile import DomoWorkflow_Tile
from domolibrary.classes.DomoWorkflow.tile.base import DomoWorkflow_Tile_Unknown
from domolibrary.classes.DomoWorkflow.tile.code_engine import (
    DomoWorkflow_Tile_CodeEngine,
)
from domolibrary.classes.DomoWorkflow.tile.conditional import (
    DomoWorkflow_Tile_Conditional,
)
from domolibrary.classes.DomoWorkflow.tile.end import DomoWorkflow_Tile_End
from domolibrary.classes.DomoWorkflow.tile.misc import DomoWorkflow_Tile_UserTask
from domolibrary.classes.DomoWorkflow.tile.start import DomoWorkflow_Tile_Start
from domolibrary.classes.DomoWorkflow.version import (
    DomoWorkflow_Version,
    DomoWorkflow_Versions,
)


class TestTileRegistry:
    def test_dispatches_root_node_to_start_tile(self):
        tile = DomoWorkflow_Tile.from_dict(
            {
                "id": "start",
                "type": "rootNode",
                "position": {"x": 80, "y": 80},
                "data": {"title": "Start"},
            }
        )
        assert isinstance(tile, DomoWorkflow_Tile_Start)
        assert tile.title == "Start"

    def test_dispatches_end_node_to_end_tile(self):
        tile = DomoWorkflow_Tile.from_dict(
            {"id": "end", "type": "endNode", "position": {}, "data": {}}
        )
        assert isinstance(tile, DomoWorkflow_Tile_End)

    def test_falls_back_to_unknown_for_unregistered_types(self, recwarn):
        tile = DomoWorkflow_Tile.from_dict(
            {"id": "x", "type": "someFutureNode", "position": {}, "data": {}}
        )
        assert isinstance(tile, DomoWorkflow_Tile_Unknown)
        assert any("someFutureNode" in str(w.message) for w in recwarn.list)

    def test_round_trips_tile_to_dict(self):
        obj = {
            "id": "start",
            "type": "rootNode",
            "position": {"x": 80.0, "y": 80.0},
            "data": {"title": "Start"},
        }
        out = DomoWorkflow_Tile.from_dict(obj).to_dict()
        assert out["id"] == "start"
        assert out["type"] == "rootNode"
        assert out["position"] == {"x": 80.0, "y": 80.0}
        assert out["data"]["title"] == "Start"


class TestDefinitionRoundTrip:
    def test_round_trips_saved_json(self):
        defn = DomoWorkflow_Definition.empty()
        start = DomoWorkflow_Tile_Start(
            id="start", tile_type="rootNode", index=0, x=80, y=80, title="Start"
        )
        ce = DomoWorkflow_Tile_CodeEngine.create(
            title="Do Thing",
            package_id="pkg-123",
            function_name="do_thing",
            version="1.0.0",
            tile_id="ce-1",
        )
        end = DomoWorkflow_Tile_End(
            id="end", tile_type="endNode", index=2, x=80, y=380, title="End"
        )
        defn.tiles = [start, ce, end]
        defn.add_edge("start", "ce-1")
        defn.add_edge("ce-1", "end")

        saved = defn.to_saved_json()
        parsed = DomoWorkflow_Definition.from_saved_json(saved)

        assert isinstance(parsed.Design, DomoWorkflow_Design)
        assert [t.id for t in parsed.tiles] == ["start", "ce-1", "end"]
        assert [t.tile_type for t in parsed.tiles] == [
            "rootNode",
            "serviceTaskNode",
            "endNode",
        ]
        assert len(parsed.edges) == 2

        ce_parsed = parsed.tiles[1]
        assert isinstance(ce_parsed, DomoWorkflow_Tile_CodeEngine)
        assert ce_parsed.package_id == "pkg-123"
        assert ce_parsed.function_name == "do_thing"

        # A second round-trip is stable
        assert json.loads(parsed.to_saved_json()) == json.loads(saved)


class TestVersionFromDict:
    def test_parses_saved_json_into_design_fields(self):
        saved = DomoWorkflow_Definition.empty().to_saved_json()
        ver = DomoWorkflow_Version.from_dict(
            {"modelId": "m-1", "version": "1.0.0", "savedJson": saved}
        )
        assert ver.model_id == "m-1"
        assert isinstance(ver, DomoWorkflow_Design)
        assert ver.saved_json is not None

    def test_keeps_design_empty_on_malformed_saved_json(self):
        ver = DomoWorkflow_Version.from_dict(
            {"modelId": "m-1", "version": "1.0.0", "savedJson": "{not json"}
        )
        assert ver.saved_json == "{not json"
        assert ver.tiles == []

    def test_marks_version_as_deployed_when_active_or_deployed_on(self):
        ver_active = DomoWorkflow_Version.from_dict(
            {"modelId": "m-1", "version": "1.0.0", "active": True}
        )
        assert ver_active.is_deployed is True

        ver_date = DomoWorkflow_Version.from_dict(
            {
                "modelId": "m-1",
                "version": "1.0.0",
                "deployedOn": "2026-08-03T00:00:00Z",
            }
        )
        assert ver_date.is_deployed is True

        ver_none = DomoWorkflow_Version.from_dict(
            {"modelId": "m-1", "version": "1.0.0", "active": False}
        )
        assert ver_none.is_deployed is False

    def test_round_trips_schema_inputs_and_outputs_through_to_dict(self):
        raw = json.loads(DomoWorkflow_Definition.empty().to_saved_json())
        raw["schema"] = {
            "inputs": {
                "datasetId": DomoWorkflow_Parameter.create(
                    "datasetId", data_type="text", value="abc"
                ).to_dict()
            },
            "outputs": {},
        }
        ver = DomoWorkflow_Version.from_dict(
            {"modelId": "m-1", "version": "1.0.0", "savedJson": json.dumps(raw)}
        )

        assert "datasetId" in ver.inputs
        round_tripped = json.loads(ver.to_dict()["savedJson"])
        assert "datasetId" in round_tripped["schema"]["inputs"]


class TestDefinitionBuilders:
    def test_set_linear_codeengine_flow_replaces_with_expected_chain(self):
        defn = DomoWorkflow_Definition.empty()

        defn.set_linear_codeengine_flow(
            package_id="pkg-123",
            package_version="1.0.0",
            function_names=[
                "get_github_pat",
                "get_domo_token",
                "update_fileset_docs",
                "update_fileset_description",
            ],
            inputs_by_function={
                "update_fileset_description": [
                    DomoWorkflow_Parameter.create(
                        "dataset_id", data_type="text", value="abc"
                    )
                ]
            },
        )

        assert len(defn.tiles) == 6
        assert len(defn.edges) == 5

        assert isinstance(defn.tiles[0], DomoWorkflow_Tile_Start)
        assert isinstance(defn.tiles[-1], DomoWorkflow_Tile_End)

        ce_tiles = defn.tiles[1:-1]
        assert [t.function_name for t in ce_tiles] == [
            "get_github_pat",
            "get_domo_token",
            "update_fileset_docs",
            "update_fileset_description",
        ]

        first_edge = defn.edges[0]
        last_edge = defn.edges[-1]
        assert first_edge.source == "start"
        assert last_edge.target == "end"

    def test_set_guarded_codeengine_flow_adds_true_false_branches(self):
        defn = DomoWorkflow_Definition.empty()

        defn.set_guarded_codeengine_flow(
            package_id="pkg-123",
            package_version="1.0.0",
            success_functions=["update_fileset_docs", "update_fileset_description"],
            failure_notification_emails=["ops@example.com"],
            inputs_by_function={
                "update_fileset_description": [
                    DomoWorkflow_Parameter.create(
                        "dataset_id", data_type="text", value="abc"
                    )
                ]
            },
        )

        assert isinstance(defn.tiles[0], DomoWorkflow_Tile_Start)
        assert isinstance(defn.tiles[-1], DomoWorkflow_Tile_End)
        assert any(
            isinstance(tile, DomoWorkflow_Tile_Conditional) for tile in defn.tiles
        )
        assert any(isinstance(tile, DomoWorkflow_Tile_UserTask) for tile in defn.tiles)
        assert [
            tile.title
            for tile in defn.tiles
            if isinstance(tile, DomoWorkflow_Tile_CodeEngine)
        ] == [
            "get_github_pat",
            "get_domo_token",
            "update_fileset_docs",
            "update_fileset_description",
        ]
        conditional_edge_titles = [
            edge.title for edge in defn.edges if edge.edge_type == "conditionEdge"
        ]
        assert conditional_edge_titles.count("True") == 2
        assert conditional_edge_titles.count("False") == 2
        assert set(conditional_edge_titles) == {"True", "False"}
        assert defn.edges[-1].target == "end"

    def test_validate_boolean_conditionals_rejects_missing_false_branch(self):
        defn = DomoWorkflow_Definition.empty()

        start = DomoWorkflow_Tile_Start(
            id="start", tile_type="rootNode", index=0, x=80, y=80, title="Start"
        )
        gateway = DomoWorkflow_Tile_Conditional(
            id="gw",
            tile_type="conditionalGatewayNode",
            index=1,
            x=80,
            y=230,
            title="Check",
            inclusive=False,
        )
        end = DomoWorkflow_Tile_End(
            id="end", tile_type="endNode", index=2, x=80, y=380, title="End"
        )
        defn.tiles = [start, gateway, end]
        defn.add_edge("start", "gw")
        defn.add_edge("gw", "end", title="True", condition_type="Basic")

        with pytest.raises(ValueError, match="must have exactly two labeled branches"):
            defn.validate_boolean_conditionals()

    def test_all_conditional_logic_tiles_have_exactly_two_outgoing_connections(self):
        defn = DomoWorkflow_Definition.empty()

        defn.set_guarded_codeengine_flow(
            package_id="pkg-123",
            package_version="1.0.0",
            success_functions=["update_fileset_docs", "update_fileset_description"],
            failure_notification_emails=["ops@example.com"],
        )

        conditional_tiles = [
            tile for tile in defn.tiles if tile.tile_type == "conditionalGatewayNode"
        ]
        assert conditional_tiles, "Expected guarded flow to include conditional tiles"

        for tile in conditional_tiles:
            outgoing_condition_edges = [
                edge
                for edge in defn.edges
                if edge.source == tile.id and edge.edge_type == "conditionEdge"
            ]
            assert len(outgoing_condition_edges) == 2, (
                f"Conditional tile {tile.title or tile.id} must have exactly "
                f"2 outgoing condition connections"
            )

    def test_validate_connection_rules_rejects_dangling_non_end_tile(self):
        defn = DomoWorkflow_Definition.empty()

        start = DomoWorkflow_Tile_Start(
            id="start", tile_type="rootNode", index=0, x=80, y=80, title="Start"
        )
        lonely = DomoWorkflow_Tile_CodeEngine.create(
            title="lonely_task",
            package_id="pkg-123",
            function_name="lonely_task",
            version="1.0.0",
            tile_id="lonely",
            x=80,
            y=230,
        )
        end = DomoWorkflow_Tile_End(
            id="end", tile_type="endNode", index=2, x=80, y=380, title="End"
        )
        defn.tiles = [start, lonely, end]
        defn.add_edge("start", "lonely")

        with pytest.raises(ValueError, match="has no outgoing connection"):
            defn.validate_connection_rules()

    def test_design_manager_exposes_tiles_and_layouts(self):
        defn = DomoWorkflow_Definition.empty()
        defn.data_list = [{"id": "lane-1", "title": "Primary"}]

        defn.set_linear_codeengine_flow(
            package_id="pkg-123",
            package_version="1.0.0",
            function_names=["get_github_pat", "get_domo_token"],
        )

        assert defn.Design is not None
        assert len(defn.Design.tiles) == len(defn.tiles)
        assert defn.Design.layouts == [{"id": "lane-1", "title": "Primary"}]

        saved_payload = json.loads(defn.to_saved_json())
        assert saved_payload["dataList"] == [{"id": "lane-1", "title": "Primary"}]

    def test_design_manager_validate_matches_definition_validate(self):
        defn = DomoWorkflow_Definition.empty()

        start = DomoWorkflow_Tile_Start(
            id="start", tile_type="rootNode", index=0, x=80, y=80, title="Start"
        )
        lonely = DomoWorkflow_Tile_CodeEngine.create(
            title="lonely_task",
            package_id="pkg-123",
            function_name="lonely_task",
            version="1.0.0",
            tile_id="lonely",
            x=80,
            y=230,
        )
        end = DomoWorkflow_Tile_End(
            id="end", tile_type="endNode", index=2, x=80, y=380, title="End"
        )
        defn.tiles = [start, lonely, end]
        defn.add_edge("start", "lonely")

        definition_errors = defn.get_connection_validation_errors()
        assert defn.Design is not None
        design_errors = defn.Design.get_connection_validation_errors()

        assert definition_errors == design_errors
        assert any("has no outgoing connection" in err for err in design_errors)


class TestDesignRepairHelpers:
    def _guarded_design(self) -> DomoWorkflow_Design:
        design = DomoWorkflow_Design.empty()
        design.set_guarded_codeengine_flow(
            package_id="pkg-123",
            package_version="1.0.0",
            success_functions=["update_fileset_docs", "update_fileset_description"],
            failure_notification_emails=["ops@example.com"],
        )
        return design

    def test_find_tile_returns_unique_match(self):
        design = self._guarded_design()
        tile = design.find_tile(title="get_github_pat")
        assert tile.title == "get_github_pat"

    def test_find_tile_raises_when_not_exactly_one_match(self):
        design = self._guarded_design()
        with pytest.raises(ValueError, match="found 0"):
            design.find_tile(title="does-not-exist")

    def test_ensure_edge_is_idempotent(self):
        design = self._guarded_design()
        before = len(design.edges)

        result = design.ensure_edge("start", "start", title="noop")
        assert result is not None
        assert len(design.edges) == before + 1

        again = design.ensure_edge("start", "start", title="noop")
        assert again is None
        assert len(design.edges) == before + 1

    def test_rewire_gateway_branches_replaces_existing_edges(self):
        design = self._guarded_design()
        gateway = next(
            tile for tile in design.tiles if tile.title == "GitHub PAT ready"
        )
        end_tile = design.find_tile(title="End", tile_type="endNode")
        docs_tile = design.find_tile(title="update_fileset_docs")

        design.rewire_gateway_branches(gateway.id, docs_tile.id, end_tile.id)

        outgoing = [edge for edge in design.edges if edge.source == gateway.id]
        assert len(outgoing) == 2
        by_label = {edge.title: edge.target for edge in outgoing}
        assert by_label == {"True": docs_tile.id, "False": end_tile.id}

    def test_prune_orphan_tiles_removes_disconnected_empty_tiles(self):
        design = self._guarded_design()
        # DomoWorkflow_Tile_Unknown is the fallback for a type the registry
        # doesn't recognize, and always warns on construction (base.py's
        # __post_init__) — using it directly here to simulate an orphaned
        # unrecognized-type tile means that warning is expected, not a bug.
        with pytest.warns(UserWarning, match="Unknown workflow tile type"):
            design.tiles.append(
                DomoWorkflow_Tile_Unknown(
                    id="stray",
                    tile_type="EMPTY",
                    index=len(design.tiles),
                    x=0,
                    y=0,
                    title="",
                )
            )

        removed = design.prune_orphan_tiles()

        assert removed == ["stray"]
        assert all(tile.id != "stray" for tile in design.tiles)

    def test_prune_orphan_tiles_keeps_connected_tiles(self):
        design = self._guarded_design()
        removed = design.prune_orphan_tiles()
        assert removed == []


@pytest.mark.asyncio
async def test_versions_manager_get_returns_versions(monkeypatch):
    payload = [
        {
            "modelId": "m-1",
            "version": "1.0.0",
            "savedJson": DomoWorkflow_Definition.empty().to_saved_json(),
        }
    ]

    async def fake_list_workflow_versions(*, auth, model_id, context):
        return SimpleNamespace(is_success=True, response=payload)

    monkeypatch.setattr(
        "domolibrary.classes.DomoWorkflow.version.workflow_routes.list_workflow_versions",
        fake_list_workflow_versions,
    )

    manager = DomoWorkflow_Versions(
        auth=SimpleNamespace(domo_instance="example-instance"),
        model_id="m-1",
    )
    versions = await manager.get()
    assert len(versions) == 1
    assert isinstance(versions[0], DomoWorkflow_Version)
    assert isinstance(versions[0], DomoWorkflow_Design)


class TestDomoWorkflowFromDict:
    def test_maps_api_fields(self):
        wf = DomoWorkflow.from_dict(
            auth=None,
            obj={
                "id": "wf-1",
                "name": "Daily Card Digest",
                "description": "desc",
                "owner": "123",
                "createdOn": "2026-01-01T00:00:00Z",
            },
        )
        assert wf.id == "wf-1"
        assert wf.name == "Daily Card Digest"
        assert wf.owner_id == "123"
        assert wf.created_dt is not None


@pytest.mark.asyncio
async def test_upsert_raises_descriptive_error_for_deployed_version(monkeypatch):
    auth = SimpleNamespace(domo_instance="example-instance")

    async def fake_get_workflow(*args, **kwargs):
        return SimpleNamespace(
            response={
                "modelId": "wf-1",
                "version": "1.0.0",
                "active": True,
                "deployedOn": "2026-08-03T00:00:00Z",
            }
        )

    monkeypatch.setattr(
        "domolibrary.classes.DomoWorkflow.core.workflow_routes.get_workflow",
        fake_get_workflow,
    )

    with pytest.raises(DomoWorkflow_DeployedVersionError) as exc_info:
        await DomoWorkflow.upsert(
            auth=auth,
            name="Test",
            description="Test",
            model_id="wf-1",
            version="1.0.0",
            saved_json=DomoWorkflow_Definition.empty().to_saved_json(),
        )

    assert "cannot be updated in place" in str(exc_info.value)


def test_version_validate_definition_reports_connection_errors():
    defn = DomoWorkflow_Definition.empty()

    start = DomoWorkflow_Tile_Start(
        id="start", tile_type="rootNode", index=0, x=80, y=80, title="Start"
    )
    gateway = DomoWorkflow_Tile_Conditional(
        id="gw",
        tile_type="conditionalGatewayNode",
        index=1,
        x=80,
        y=230,
        title="Check",
        inclusive=False,
    )
    end = DomoWorkflow_Tile_End(
        id="end", tile_type="endNode", index=2, x=80, y=380, title="End"
    )
    defn.tiles = [start, gateway, end]
    defn.add_edge("start", "gw")
    defn.add_edge("gw", "end", title="True", condition_type="Basic")

    version = DomoWorkflow_Version.from_dict(
        {
            "modelId": "m-1",
            "version": "1.0.4",
            "savedJson": defn.to_saved_json(),
        }
    )

    is_valid, errors = version.validate_definition()
    assert is_valid is False
    assert any("must have exactly two" in e for e in errors)


@pytest.mark.asyncio
async def test_version_validate_with_domo_uses_parent_auth(monkeypatch):
    captured = {}

    async def fake_validate_workflow_model(*, auth, body, context):
        captured["auth"] = auth
        captured["body"] = body
        return SimpleNamespace(is_success=True, response={"valid": True})

    monkeypatch.setattr(
        "domolibrary.classes.DomoWorkflow.design.workflow_routes.validate_workflow_model",
        fake_validate_workflow_model,
    )

    definition = DomoWorkflow_Definition.empty()
    definition.set_linear_codeengine_flow(
        package_id="pkg-123",
        package_version="1.0.0",
        function_names=["get_github_pat", "get_domo_token"],
    )

    version = DomoWorkflow_Version.from_dict(
        {
            "modelId": "m-1",
            "version": "1.0.4",
            "savedJson": definition.to_saved_json(),
        },
        parent=SimpleNamespace(auth=SimpleNamespace(domo_instance="example-instance")),
    )

    res = await version.validate_with_domo()

    assert res.response["valid"] is True
    assert captured["auth"].domo_instance == "example-instance"
    assert "designElements" in captured["body"]


@pytest.mark.asyncio
async def test_validate_model_version_reports_missing_workflow(monkeypatch):
    async def fake_get_workflow_by_id(*args, **kwargs):
        return SimpleNamespace(is_success=False, response=None)

    monkeypatch.setattr(
        "domolibrary.classes.DomoWorkflow.core.workflow_routes.get_workflow_by_id",
        fake_get_workflow_by_id,
    )

    is_valid, errors = await DomoWorkflow.validate_model_version(
        auth=SimpleNamespace(domo_instance="example-instance"),
        model_id="missing-model",
        version="1.0.0",
    )

    assert is_valid is False
    assert "workflow not found: missing-model" in errors


@pytest.mark.asyncio
async def test_validate_model_version_runs_local_structural_checks(monkeypatch):
    defn = DomoWorkflow_Definition.empty()
    defn.set_guarded_codeengine_flow(
        package_id="pkg-123",
        package_version="1.0.0",
        success_functions=["update_fileset_docs", "update_fileset_description"],
        failure_notification_emails=["ops@example.com"],
    )

    async def fake_get_workflow_by_id(*args, **kwargs):
        return SimpleNamespace(
            is_success=True, response={"id": "m-1", "name": "Fileset Ops"}
        )

    async def fake_get_workflow(*args, **kwargs):
        return SimpleNamespace(
            is_success=True,
            response={
                "modelId": "m-1",
                "version": "1.0.4",
                "savedJson": defn.to_saved_json(),
            },
        )

    monkeypatch.setattr(
        "domolibrary.classes.DomoWorkflow.core.workflow_routes.get_workflow_by_id",
        fake_get_workflow_by_id,
    )
    monkeypatch.setattr(
        "domolibrary.classes.DomoWorkflow.version.workflow_routes.get_workflow",
        fake_get_workflow,
    )

    is_valid, errors = await DomoWorkflow.validate_model_version(
        auth=SimpleNamespace(domo_instance="example-instance"),
        model_id="m-1",
        version="1.0.4",
    )

    assert is_valid is True
    assert errors == []


def _param_without_nullable_or_defaults(**overrides) -> dict:
    """A parameter payload as Domo returns it for AI agent / dataset query tiles."""
    obj = {
        "id": "p1",
        "paramName": "prompt",
        "displayName": "Prompt",
        "dataType": "text",
        "isList": False,
        "required": True,
        "value": "hello",
        "flag": "input",
        "visible": True,
        "children": [],
        "aiDescription": None,
        "configType": None,
        "customMappingType": None,
        "entitySubType": None,
        "mappedTo": None,
    }
    obj.update(overrides)
    return obj


class TestParameterExactRoundTrip:
    def test_absent_nullable_and_default_values_stay_absent(self):
        obj = _param_without_nullable_or_defaults()
        out = DomoWorkflow_Parameter.from_dict(obj).to_dict()
        assert "nullable" not in out
        assert "defaultValues" not in out
        assert out == obj

    def test_present_nullable_and_default_values_are_preserved(self):
        obj = _param_without_nullable_or_defaults(
            nullable=False, defaultValues={"a": 1}
        )
        out = DomoWorkflow_Parameter.from_dict(obj).to_dict()
        assert out == obj

    def test_explicit_null_default_values_is_preserved(self):
        obj = _param_without_nullable_or_defaults(nullable=True, defaultValues=None)
        out = DomoWorkflow_Parameter.from_dict(obj).to_dict()
        assert out == obj

    def test_programmatic_change_is_emitted_when_source_lacked_key(self):
        param = DomoWorkflow_Parameter.from_dict(_param_without_nullable_or_defaults())
        param.nullable = True
        param.default_values = {"x": 1}
        out = param.to_dict()
        assert out["nullable"] is True
        assert out["defaultValues"] == {"x": 1}

    def test_ai_agent_tile_round_trips_parameters_with_keys_absent(self):
        prompt = _param_without_nullable_or_defaults()
        result = _param_without_nullable_or_defaults(id="p2", paramName="result")
        obj = {
            "id": "agent-1",
            "type": "AI_AGENT",
            "position": {"x": 0, "y": 0},
            "data": {
                "title": "Agent",
                "prompt": prompt,
                "result": result,
                "agent": {"instructions": "x"},
            },
        }
        out = DomoWorkflow_Tile.from_dict(obj).to_dict()
        assert out["data"]["prompt"] == prompt
        assert out["data"]["result"] == result

    def test_dataset_query_tile_round_trips_parameters_with_keys_absent(self):
        dataset = _param_without_nullable_or_defaults(
            id="d1", paramName="dataset", dataType="dataset"
        )
        query = _param_without_nullable_or_defaults(id="q1", paramName="query")
        result = _param_without_nullable_or_defaults(
            id="r1", paramName="result", dataType="object"
        )
        obj = {
            "id": "dq-1",
            "type": "DATASET_QUERY_TASK",
            "position": {"x": 0, "y": 0},
            "data": {
                "title": "Query",
                "dataset": dataset,
                "query": query,
                "result": result,
            },
        }
        out = DomoWorkflow_Tile.from_dict(obj).to_dict()
        assert out["data"]["dataset"] == dataset
        assert out["data"]["query"] == query
        assert out["data"]["result"] == result

    def test_create_output_keeps_nullable_and_default_values(self):
        out = DomoWorkflow_Parameter.create(param_name="x").to_dict()
        assert out["nullable"] is False
        assert out["defaultValues"] is None
