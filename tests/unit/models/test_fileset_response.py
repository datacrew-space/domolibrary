"""Tests for FilesetResponse pydantic model.

Tests validate the model against actual API responses from sandbox-instance.
"""

import sys

import pytest

sys.path.insert(0, "src")

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.models.fileset import FilesetResponse
from domolibrary.routes.filesets import get_fileset_by_id, search_filesets


@pytest.fixture
def auth():
    """Sandbox instance auth for integration tests."""
    import os

    return DomoTokenAuth(
        domo_instance="sandbox-instance",
        domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
    )


@pytest.mark.integration
class TestFilesetResponseFromAPI:
    """Test FilesetResponse model against real API responses."""

    @pytest.mark.asyncio
    async def test_parse_get_fileset_by_id_response(self, auth):
        """Test that FilesetResponse correctly parses get_fileset_by_id response."""
        # Get a fileset ID first
        res = await search_filesets(auth=auth, body={})
        assert res.is_success, f"search_filesets failed: {res.status}"

        filesets = (
            res.response.get("fileSets", res.response)
            if isinstance(res.response, dict)
            else res.response
        )
        assert isinstance(filesets, list), f"Expected list, got {type(filesets)}"
        assert len(filesets) > 0, "No filesets found"

        fileset_id = filesets[0]["id"]

        # Get fileset details
        detail_res = await get_fileset_by_id(auth=auth, fileset_id=fileset_id)
        assert detail_res.is_success, f"get_fileset_by_id failed: {detail_res.status}"
        assert isinstance(detail_res.response, dict), (
            f"Expected dict, got {type(detail_res.response)}"
        )

        # Parse with pydantic model
        model = FilesetResponse.model_validate(detail_res.response)

        # Verify fields are parsed correctly
        assert model.id == fileset_id
        assert model.name is not None
        assert isinstance(model.ai_enabled, bool)
        assert model.connector == "DOMO"
        assert isinstance(model.size, int)
        assert isinstance(model.file_count, int)

        # Verify snake_case aliases work
        assert model.ai_enabled == detail_res.response.get("aiEnabled", False)
        assert model.file_count == detail_res.response.get("fileCount", 0)
        assert model.created_by == detail_res.response.get("createdBy")

        print(
            f"✅ Parsed: {model.name} (id={model.id}, ai_enabled={model.ai_enabled}, file_count={model.file_count})"
        )

    @pytest.mark.asyncio
    async def test_parse_multiple_filesets(self, auth):
        """Test that FilesetResponse can parse multiple filesets from search."""
        from pydantic import TypeAdapter

        res = await search_filesets(auth=auth, body={})
        assert res.is_success

        filesets = (
            res.response.get("fileSets", res.response)
            if isinstance(res.response, dict)
            else res.response
        )
        assert len(filesets) > 0

        # Parse list with TypeAdapter
        adapter = TypeAdapter(list[FilesetResponse])
        models = adapter.validate_python(filesets)

        assert len(models) == len(filesets)
        for model in models:
            assert model.id is not None
            assert model.name is not None

        print(f"✅ Parsed {len(models)} fileset models")

    def test_parse_minimal_response(self):
        """Test that FilesetResponse handles minimal responses with required fields."""
        # API always returns id and name, so test with those
        minimal = {"id": "test-id", "name": "Test"}
        model = FilesetResponse.model_validate(minimal)

        assert model.id == "test-id"
        assert model.name == "Test"
        assert model.description is None  # API returns null
        assert not model.ai_enabled  # default
        assert model.connector == "DOMO"  # default
        assert model.size == 0  # default
        assert model.file_count == 0  # default

    def test_parse_response_with_null_description(self):
        """Test that FilesetResponse handles null description from API."""
        # This is the actual case we found in the API
        data = {
            "id": "test-id",
            "name": "Test Fileset",
            "description": None,  # API returns null
            "aiEnabled": False,
            "connector": "DOMO",
            "size": 0,
            "fileCount": 0,
        }
        model = FilesetResponse.model_validate(data)

        assert model.id == "test-id"
        assert model.name == "Test Fileset"
        assert model.description is None  # null from API

    def test_parse_full_response(self):
        """Test that FilesetResponse handles full responses."""
        full = {
            "id": "test-id",
            "name": "Test Fileset",
            "description": "A test fileset",
            "aiEnabled": True,
            "indexStatus": "indexed",
            "connector": "S3",
            "created": "2026-01-01T00:00:00Z",
            "createdBy": 12345,
            "updated": "2026-01-02T00:00:00Z",
            "updatedBy": 12346,
            "owner": "12345",
            "accountId": 789,
            "connectorContext": "some-context",
            "permission": "OWNER",
            "size": 1024,
            "fileCount": 5,
            "extraUnknownField": "should be ignored",
        }
        model = FilesetResponse.model_validate(full)

        assert model.id == "test-id"
        assert model.name == "Test Fileset"
        assert model.description == "A test fileset"
        assert model.ai_enabled
        assert model.index_status == "indexed"
        assert model.connector == "S3"
        assert model.created == "2026-01-01T00:00:00Z"
        assert model.created_by == 12345
        assert model.updated_by == 12346
        assert model.owner == "12345"
        assert model.account_id == 789
        assert model.connector_context == "some-context"
        assert model.permission == "OWNER"
        assert model.size == 1024
        assert model.file_count == 5

    def test_model_dump_by_alias(self):
        """Test that model_dump(by_alias=True) returns camelCase."""
        model = FilesetResponse(
            id="test-id", name="Test", ai_enabled=True, created_by=123, file_count=5
        )

        dumped = model.model_dump(by_alias=True)

        assert "aiEnabled" in dumped
        assert "createdBy" in dumped
        assert "fileCount" in dumped
        assert dumped["aiEnabled"]
        assert dumped["createdBy"] == 123
        assert dumped["fileCount"] == 5
