from __future__ import annotations

import pytest

from domolibrary.base.exceptions import DomoError
from domolibrary.integrations.DescribeDataflowArtifacts import (
    DescribeDataflowArtifactNotFoundError,
    DescribeDataflowArtifactPermissionError,
    DescribeDataflowArtifactService,
)


class _FakeResponse:
    def __init__(self, response):
        self.response = response


class _FakeRouteError(DomoError):
    def __init__(self, status: int):
        super().__init__(message=f"status={status}", status=status)


@pytest.mark.asyncio
async def test_get_by_dataflow_id_returns_stable_contract(monkeypatch):
    service = DescribeDataflowArtifactService(auth=object())

    async def _get_datastores(**kwargs):
        return _FakeResponse([{"id": "ds-1", "name": "describe-dataflow"}])

    async def _get_collections(**kwargs):
        return _FakeResponse([{"id": "col-1", "name": "dataflow_artifacts"}])

    async def _get_documents(**kwargs):
        return _FakeResponse(
            [
                {
                    "id": "doc-1",
                    "content": {
                        "dataflow_id": "df-1",
                        "schema_version": "v2",
                        "generated_at_utc": "2026-05-16T10:00:00Z",
                        "owner": "alice",
                        "database_type": "MAGIC",
                        "action_count": 12,
                        "has_datascience_tiles": True,
                        "artifact_markdown": "# md",
                        "artifact_payload": {"summary": {"id": "df-1"}},
                        "artifact_expression_docs": {"x": 1},
                    },
                }
            ]
        )

    monkeypatch.setattr(
        "domolibrary.routes.appdb.datastores.get_datastores", _get_datastores
    )
    monkeypatch.setattr(
        "domolibrary.routes.appdb.collections.get_collections", _get_collections
    )
    monkeypatch.setattr(
        "domolibrary.routes.appdb.documents.get_documents_from_collection",
        _get_documents,
    )

    result = await service.get_by_dataflow_id("df-1")

    assert result["document_id"] == "doc-1"
    assert result["dataflow_id"] == "df-1"
    assert result["schema_version"] == "v2"
    assert result["owner"] == "alice"


@pytest.mark.asyncio
async def test_list_artifacts_filters_owner_database_type_updated_after(monkeypatch):
    service = DescribeDataflowArtifactService(auth=object())

    async def _get_datastores(**kwargs):
        return _FakeResponse([{"id": "ds-1", "name": "describe-dataflow"}])

    async def _get_collections(**kwargs):
        return _FakeResponse([{"id": "col-1", "name": "dataflow_artifacts"}])

    async def _get_documents(**kwargs):
        return _FakeResponse(
            [
                {
                    "id": "doc-a",
                    "content": {
                        "dataflow_id": "df-a",
                        "generated_at_utc": "2026-05-16T11:00:00Z",
                        "owner": "alice",
                        "database_type": "MAGIC",
                        "action_count": 3,
                        "has_datascience_tiles": False,
                        "schema_version": "v2",
                    },
                },
                {
                    "id": "doc-b",
                    "content": {
                        "dataflow_id": "df-b",
                        "generated_at_utc": "2026-05-15T09:00:00Z",
                        "owner": "alice",
                        "database_type": "MYSQL",
                        "action_count": 4,
                        "has_datascience_tiles": True,
                        "schema_version": "v2",
                    },
                },
                {
                    "id": "doc-c",
                    "content": {
                        "dataflow_id": "df-c",
                        "generated_at_utc": "2026-05-16T08:00:00Z",
                        "owner": "bob",
                        "database_type": "MAGIC",
                        "action_count": 6,
                        "has_datascience_tiles": True,
                        "schema_version": "v2",
                    },
                },
            ]
        )

    monkeypatch.setattr(
        "domolibrary.routes.appdb.datastores.get_datastores", _get_datastores
    )
    monkeypatch.setattr(
        "domolibrary.routes.appdb.collections.get_collections", _get_collections
    )
    monkeypatch.setattr(
        "domolibrary.routes.appdb.documents.get_documents_from_collection",
        _get_documents,
    )

    result = await service.list_artifacts(
        owner="alice",
        database_type="MAGIC",
        updated_after="2026-05-16T10:30:00Z",
        limit=10,
    )

    assert len(result) == 1
    assert result[0]["dataflow_id"] == "df-a"


@pytest.mark.asyncio
async def test_permission_error_is_distinct_from_not_found(monkeypatch):
    service = DescribeDataflowArtifactService(auth=object())

    async def _forbidden_datastores(**kwargs):
        raise _FakeRouteError(status=403)

    monkeypatch.setattr(
        "domolibrary.routes.appdb.datastores.get_datastores", _forbidden_datastores
    )

    with pytest.raises(DescribeDataflowArtifactPermissionError):
        await service.list_artifacts()


@pytest.mark.asyncio
async def test_not_found_error_for_missing_artifact(monkeypatch):
    service = DescribeDataflowArtifactService(auth=object())

    async def _get_datastores(**kwargs):
        return _FakeResponse([{"id": "ds-1", "name": "describe-dataflow"}])

    async def _get_collections(**kwargs):
        return _FakeResponse([{"id": "col-1", "name": "dataflow_artifacts"}])

    async def _get_documents(**kwargs):
        return _FakeResponse([])

    monkeypatch.setattr(
        "domolibrary.routes.appdb.datastores.get_datastores", _get_datastores
    )
    monkeypatch.setattr(
        "domolibrary.routes.appdb.collections.get_collections", _get_collections
    )
    monkeypatch.setattr(
        "domolibrary.routes.appdb.documents.get_documents_from_collection",
        _get_documents,
    )

    with pytest.raises(DescribeDataflowArtifactNotFoundError):
        await service.get_by_dataflow_id("df-missing")


@pytest.mark.asyncio
async def test_unknown_route_error_propagates(monkeypatch):
    service = DescribeDataflowArtifactService(auth=object())

    async def _broken_datastores(**kwargs):
        raise RuntimeError("a bug")

    monkeypatch.setattr(
        "domolibrary.routes.appdb.datastores.get_datastores", _broken_datastores
    )

    with pytest.raises(RuntimeError, match="a bug"):
        await service.list_artifacts()
