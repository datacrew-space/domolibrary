"""Tests for the data-model (semantic model) layer.

Uses real captured payloads from sandbox-instance as fixtures:
- data_model_schema_indexed.json  (displayType "data-model")
- dataset_view_*_schema_indexed.json (displayType "dataset-view")
- data_model_meta.json / dataset_view_meta.json (datasource metadata)
"""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import domolibrary.routes.dataset as dataset_routes
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoDataset.data_model_definition import DataModelTemplate
from domolibrary.classes.DomoDataset.semantic_model import DomoSemanticModel
from domolibrary.classes.DomoDataset.view import DomoDatasetView
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.datacenter.core import generate_semantic_model_search_body
from domolibrary.routes.dataset import core as dataset_routes_core
from domolibrary.routes.dataset import dataset_views as dataset_routes_dataset_views

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _auth(instance: str = "sandbox-instance"):
    auth = MagicMock()
    auth.domo_instance = instance
    return auth


# ---------------------------------------------------------------------------
# DataModelTemplate parser (the model key)
# ---------------------------------------------------------------------------


class TestDataModelTemplate:
    def test_parses_tables(self):
        dm = DataModelTemplate.from_dict(_load("data_model_schema_indexed.json"))
        assert dm.data_source_id == "d79d458e-7959-4caa-9114-a4aba4c04e8a"
        assert set(dm.objects) == {"DomoStats - Activity Log", "DomoStats - People"}
        assert dm.source_dataset_ids == {
            "c29934de-1a17-45ee-b70a-5980a147f99a",
            "ef07c571-e2bf-44d4-b6d1-98f610a06173",
        }

    def test_parses_join_criteria(self):
        dm = DataModelTemplate.from_dict(_load("data_model_schema_indexed.json"))
        assert len(dm.relationships) == 1
        rel = dm.relationships[0]
        assert rel.left == "DomoStats - People"
        assert rel.right == "DomoStats - Activity Log"
        assert rel.cardinality == "one_to_many"
        assert rel.join_type == "INNER"
        assert rel.primary is True
        # backticks stripped on keys
        assert rel.left_keys == ["User ID"]
        assert rel.right_keys == ["User_ID"]
        assert dm.primary_relationship is rel

    def test_parses_modeled_columns(self):
        dm = DataModelTemplate.from_dict(_load("data_model_schema_indexed.json"))
        by_name = {o.name: o for o in dm.tables}
        assert len(by_name["DomoStats - Activity Log"].columns) == 17
        assert len(by_name["DomoStats - People"].columns) == 27
        col = by_name["DomoStats - Activity Log"].columns[0]
        assert col.reference_data_source_id == "c29934de-1a17-45ee-b70a-5980a147f99a"

    def test_used_columns_by_dataset(self):
        dm = DataModelTemplate.from_dict(_load("data_model_schema_indexed.json"))
        used = dm.used_columns_by_dataset()
        assert set(used) == dm.source_dataset_ids
        # join keys are included
        assert "User_ID" in used["c29934de-1a17-45ee-b70a-5980a147f99a"]

    def test_empty_model_is_safe(self):
        dm = DataModelTemplate.from_dict({"name": "x", "tables": []})
        assert dm.tables == []
        assert dm.relationships == []
        assert dm.source_dataset_ids == set()

    def test_to_schema_round_trips_to_put_payload(self):
        # Parse the live schema/indexed (read) response, serialize, and compare
        # against the live PUT payload's `schema` object.
        dm = DataModelTemplate.from_dict(_load("data_model_schema_indexed.json"))
        schema = dm.to_schema()
        expected = _load("data_model_put_schema.json")

        assert set(schema["objects"]) == set(expected["objects"])
        for name, exp_obj in expected["objects"].items():
            got = schema["objects"][name]
            assert got["type"] == exp_obj["type"]
            assert got["datasource"] == exp_obj["datasource"]
            assert got["include"] == exp_obj["include"]
            assert got["exclude"] == exp_obj["exclude"]

        assert len(schema["relationships"]) == 1
        rel, exp_rel = schema["relationships"][0], expected["relationships"][0]
        assert rel["left"] == exp_rel["left"]
        assert rel["right"] == exp_rel["right"]
        assert rel["cardinality"] == exp_rel["cardinality"]
        assert rel["joinType"] == exp_rel["joinType"]
        assert rel["primary"] == exp_rel["primary"]
        # keys round-trip un-backticked, in the {@type,v,columnName} shape
        assert rel["leftKeys"] == exp_rel["leftKeys"]
        assert rel["rightKeys"] == exp_rel["rightKeys"]


# ---------------------------------------------------------------------------
# DomoSemanticModel entity + factory dispatch
# ---------------------------------------------------------------------------


class TestDomoSemanticModel:
    def test_discriminator(self):
        assert DomoSemanticModel._is_semantic_model({"displayType": "data-model"})
        assert DomoSemanticModel._is_semantic_model({"type": "data-model"})
        assert not DomoSemanticModel._is_semantic_model({"displayType": "dataset-view"})
        assert not DomoSemanticModel._is_semantic_model({"displayType": "webform"})

    def test_from_dict(self):
        m = DomoSemanticModel.from_dict(auth=_auth(), obj=_load("data_model_meta.json"))
        assert isinstance(m, DomoSemanticModel)
        assert m.id == "d79d458e-7959-4caa-9114-a4aba4c04e8a"
        assert m.is_semantic_model is True
        assert m.Model is not None
        assert m.Lineage is not None  # inherited lineage support

    def test_display_url(self):
        m = DomoSemanticModel.from_dict(auth=_auth(), obj=_load("data_model_meta.json"))
        assert m.display_url == (
            "https://sandbox-instance.domo.com/datamodels/"
            "d79d458e-7959-4caa-9114-a4aba4c04e8a"
        )

    def test_factory_routes_data_model(self):
        ds = DomoDataset.from_dict(auth=_auth(), obj=_load("data_model_meta.json"))
        assert type(ds) is DomoSemanticModel

    def test_factory_still_routes_view(self):
        ds = DomoDataset.from_dict(auth=_auth(), obj=_load("dataset_view_meta.json"))
        assert type(ds) is DomoDatasetView


# ---------------------------------------------------------------------------
# Search body
# ---------------------------------------------------------------------------


class TestSemanticModelSearchBody:
    def test_query_profile_and_facet(self):
        body = generate_semantic_model_search_body()
        assert body["queryProfile"] == "SEMANTIC_MODEL"
        assert body["entities"] == ["DATASET"]
        facet = body["filters"][0]
        assert facet["field"] == "dataprovidername_facet"
        assert facet["value"] == "Semantic Model"

    def test_last_updated_bucket(self):
        body = generate_semantic_model_search_body(last_updated_bucket="LAST_WEEK")
        fields = [f.get("field") for f in body["filters"]]
        assert "last_updated" in fields


# ---------------------------------------------------------------------------
# Update delegation (class -> route)
# ---------------------------------------------------------------------------


class TestUpdateDelegation:
    @pytest.mark.asyncio
    async def test_view_definition_update_delegates(self, monkeypatch):
        captured: dict = {}

        async def fake_update_view(**kwargs):
            captured.update(kwargs)
            return ResponseGetData(status=200, response={}, is_success=True)

        monkeypatch.setattr(
            dataset_routes_dataset_views, "update_view", fake_update_view
        )

        view = DomoDatasetView.from_dict(
            auth=_auth(), obj=_load("dataset_view_meta.json")
        )
        await view.Definition.update(
            schema={"dataSourceId": view.id}, data_source_name="X"
        )

        assert captured["view_id"] == view.id
        assert captured["schema"] == {"dataSourceId": view.id}
        assert captured["data_source_name"] == "X"

    @pytest.mark.asyncio
    async def test_view_update_builds_schema_when_none_given(self, monkeypatch):
        captured: dict = {}

        async def fake_update_view(**kwargs):
            captured.update(kwargs)
            return ResponseGetData(status=200, response={}, is_success=True)

        monkeypatch.setattr(
            dataset_routes_dataset_views, "update_view", fake_update_view
        )

        view = DomoDatasetView.from_dict(
            auth=_auth(), obj=_load("dataset_view_meta.json")
        )

        async def fake_build_put_schema(**kwargs):
            return {"built": True}

        # no schema passed -> manager builds it from the loaded definition
        monkeypatch.setattr(view.Definition, "build_put_schema", fake_build_put_schema)
        await view.Definition.update()

        assert captured["schema"] == {"built": True}
        assert captured["view_id"] == view.id

    @pytest.mark.asyncio
    async def test_dataset_update_properties_delegates_and_updates_self(
        self, monkeypatch
    ):
        captured: dict = {}

        async def fake_update_props(**kwargs):
            captured.update(kwargs)
            return ResponseGetData(status=200, response={}, is_success=True)

        monkeypatch.setattr(
            dataset_routes_core, "update_dataset_properties", fake_update_props
        )

        ds = DomoDataset.from_dict(auth=_auth(), obj=_load("dataset_view_meta.json"))
        await ds.update_properties(name="Renamed", description="New desc")

        assert captured["dataset_id"] == ds.id
        assert captured["name"] == "Renamed"
        assert ds.name == "Renamed"
        assert ds.description == "New desc"

    @pytest.mark.asyncio
    async def test_datasets_get_by_ids_returns_typed(self, monkeypatch):
        from domolibrary.classes.DomoDataset.manager import DomoDatasets

        async def fake_bulk(**kwargs):
            return ResponseGetData(
                status=200,
                response=[
                    _load("data_model_meta.json"),
                    _load("dataset_view_meta.json"),
                ],
                is_success=True,
            )

        monkeypatch.setattr(dataset_routes_core, "get_datasets_by_ids", fake_bulk)

        items = await DomoDatasets(auth=_auth()).get_by_ids(["a", "b"])
        kinds = sorted(type(i).__name__ for i in items)
        # bulk fetch dispatches to the right subclass per displayType
        assert kinds == ["DomoDatasetView", "DomoSemanticModel"]

    @pytest.mark.asyncio
    async def test_model_update_serializes_template_and_delegates(self, monkeypatch):
        captured: dict = {}

        async def fake_update_sm(**kwargs):
            captured.update(kwargs)
            return ResponseGetData(status=200, response={}, is_success=True)

        monkeypatch.setattr(
            dataset_routes_dataset_views, "update_semantic_model", fake_update_sm
        )

        model = DomoSemanticModel.from_dict(
            auth=_auth(), obj=_load("data_model_meta.json")
        )
        # simulate a prior .get() that loaded the definition, then an edit
        model.Model.template = DataModelTemplate.from_dict(
            _load("data_model_schema_indexed.json")
        )

        await model.Model.update(data_source_name="New Model")

        assert captured["model_id"] == model.id
        assert captured["data_source_name"] == "New Model"
        # schema serialized from the template (round-trip)
        assert set(captured["schema"]["objects"]) == {
            "DomoStats - Activity Log",
            "DomoStats - People",
        }
        assert len(captured["schema"]["relationships"]) == 1


# ---------------------------------------------------------------------------
# DataModelRelationship alias field
# ---------------------------------------------------------------------------


class TestDataModelRelationshipAlias:
    def test_alias_defaults_to_none(self):
        from domolibrary.classes.DomoDataset.data_model_definition import (
            DataModelRelationship,
        )

        rel = DataModelRelationship(
            left="A",
            right="B",
            cardinality="one_to_many",
            join_type="LEFT",
            primary=True,
            left_keys=["k"],
            right_keys=["k"],
        )
        assert rel.alias is None
        assert rel.to_schema()["alias"] is None

    def test_alias_round_trips(self):
        from domolibrary.classes.DomoDataset.data_model_definition import (
            DataModelRelationship,
        )

        rel = DataModelRelationship(
            left="A",
            right="B",
            cardinality="one_to_many",
            join_type="LEFT",
            primary=False,
            left_keys=["k"],
            right_keys=["k"],
            alias="B_alias",
        )
        schema = rel.to_schema()
        assert schema["alias"] == "B_alias"

        # from_dict reads alias back
        rel2 = DataModelRelationship.from_dict(schema)
        assert rel2.alias == "B_alias"

    def test_from_dict_alias_absent_defaults_none(self):
        from domolibrary.classes.DomoDataset.data_model_definition import (
            DataModelRelationship,
        )

        rel = DataModelRelationship.from_dict(
            {
                "left": "A",
                "right": "B",
                "primary": True,
                "leftKeys": [{"@type": "COLUMN", "v": 1, "columnName": "k"}],
                "rightKeys": [{"@type": "COLUMN", "v": 1, "columnName": "k"}],
            }
        )
        assert rel.alias is None
