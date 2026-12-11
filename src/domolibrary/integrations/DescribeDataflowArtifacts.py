from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..auth.base import DomoAuth
from ..base.exceptions import DomoError
from ..routes.appdb import collections as appdb_routes_collections
from ..routes.appdb import datastores as appdb_routes_datastores
from ..routes.appdb import documents as appdb_routes_documents


class DescribeDataflowArtifactError(Exception):
    """Base error for describe-dataflow artifact consumer surface."""


class DescribeDataflowArtifactNotFoundError(DescribeDataflowArtifactError):
    """Raised when artifact or AppDB collection context cannot be found."""


class DescribeDataflowArtifactPermissionError(DescribeDataflowArtifactError):
    """Raised when caller lacks permission to read AppDB artifacts."""


@dataclass
class DescribeDataflowArtifactService:
    auth: DomoAuth
    datastore_name: str = "describe-dataflow"
    collection_name: str = "dataflow_artifacts"

    @staticmethod
    def _status_code_from_exception(err: DomoError) -> int | None:
        status = err.status
        if isinstance(status, int):
            return status

        response_obj = getattr(err, "res", None)
        nested_status = getattr(response_obj, "status", None)
        if isinstance(nested_status, int):
            return nested_status
        return None

    @staticmethod
    def _normalize_doc(doc: dict[str, Any]) -> dict[str, Any]:
        content = doc.get("content") if isinstance(doc, dict) else {}
        content = content if isinstance(content, dict) else {}
        return {
            "document_id": doc.get("id"),
            "dataflow_id": content.get("dataflow_id"),
            "schema_version": content.get("schema_version")
            or content.get("artifact_version"),
            "generated_at_utc": content.get("generated_at_utc"),
            "owner": content.get("owner"),
            "database_type": content.get("database_type"),
            "action_count": content.get("action_count"),
            "has_datascience_tiles": content.get("has_datascience_tiles"),
            "artifact_markdown": content.get("artifact_markdown"),
            "artifact_payload": content.get("artifact_payload"),
            "artifact_expression_docs": content.get("artifact_expression_docs"),
        }

    @staticmethod
    def _parse_iso8601(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            normalized = value.replace("Z", "+00:00")
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None

    async def _resolve_collection_id(self) -> str:
        try:
            datastores_res = await appdb_routes_datastores.get_datastores(
                auth=self.auth
            )
        except DomoError as err:
            status = self._status_code_from_exception(err)
            if status in {401, 403}:
                raise DescribeDataflowArtifactPermissionError(
                    "Not authorized to read AppDB datastores"
                ) from err
            raise

        datastores = (
            datastores_res.response if isinstance(datastores_res.response, list) else []
        )
        datastore = next(
            (
                ds
                for ds in datastores
                if ds.get("name") == self.datastore_name
                or ds.get("appName") == self.datastore_name
            ),
            None,
        )
        if not datastore:
            raise DescribeDataflowArtifactNotFoundError(
                f"Datastore not found: {self.datastore_name}"
            )

        datastore_id = datastore.get("id")
        try:
            collections_res = await appdb_routes_collections.get_collections(
                auth=self.auth,
                datastore_id=datastore_id,
            )
        except DomoError as err:
            status = self._status_code_from_exception(err)
            if status in {401, 403}:
                raise DescribeDataflowArtifactPermissionError(
                    "Not authorized to read AppDB collections"
                ) from err
            raise

        collections = (
            collections_res.response
            if isinstance(collections_res.response, list)
            else []
        )
        collection = next(
            (col for col in collections if col.get("name") == self.collection_name),
            None,
        )
        if not collection:
            raise DescribeDataflowArtifactNotFoundError(
                f"Collection not found: {self.collection_name}"
            )

        collection_id = collection.get("id")
        if not collection_id:
            raise DescribeDataflowArtifactNotFoundError(
                f"Collection has no id: {self.collection_name}"
            )

        return str(collection_id)

    async def get_by_dataflow_id(self, dataflow_id: str) -> dict[str, Any]:
        if not dataflow_id:
            raise ValueError("dataflow_id is required")

        collection_id = await self._resolve_collection_id()

        try:
            query_res = await appdb_routes_documents.get_documents_from_collection(
                auth=self.auth,
                collection_id=collection_id,
                query={"content.dataflow_id": dataflow_id},
            )
        except DomoError as err:
            status = self._status_code_from_exception(err)
            if status in {401, 403}:
                raise DescribeDataflowArtifactPermissionError(
                    "Not authorized to read AppDB documents"
                ) from err
            raise

        docs = query_res.response if isinstance(query_res.response, list) else []
        if not docs:
            raise DescribeDataflowArtifactNotFoundError(
                f"Artifact not found for dataflow_id={dataflow_id}"
            )

        return self._normalize_doc(docs[0])

    async def list_artifacts(
        self,
        owner: str | None = None,
        database_type: str | None = None,
        updated_after: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        if limit <= 0:
            raise ValueError("limit must be > 0")

        collection_id = await self._resolve_collection_id()

        query: dict[str, Any] = {}
        if owner:
            query["content.owner"] = owner
        if database_type:
            query["content.database_type"] = database_type

        try:
            query_res = await appdb_routes_documents.get_documents_from_collection(
                auth=self.auth,
                collection_id=collection_id,
                query=query,
            )
        except DomoError as err:
            status = self._status_code_from_exception(err)
            if status in {401, 403}:
                raise DescribeDataflowArtifactPermissionError(
                    "Not authorized to list AppDB documents"
                ) from err
            raise

        docs = query_res.response if isinstance(query_res.response, list) else []
        normalized = [self._normalize_doc(doc) for doc in docs]

        if updated_after:
            cutoff = self._parse_iso8601(updated_after)
            if cutoff is None:
                raise ValueError("updated_after must be an ISO-8601 timestamp")

            normalized = [
                row
                for row in normalized
                if (
                    self._parse_iso8601(row.get("generated_at_utc"))
                    or datetime.min.replace(tzinfo=UTC)
                )
                > cutoff
            ]

        if owner:
            normalized = [row for row in normalized if row.get("owner") == owner]
        if database_type:
            normalized = [
                row for row in normalized if row.get("database_type") == database_type
            ]

        normalized.sort(key=lambda row: row.get("generated_at_utc") or "", reverse=True)

        summaries: list[dict[str, Any]] = []
        for row in normalized[:limit]:
            summaries.append(
                {
                    "document_id": row.get("document_id"),
                    "dataflow_id": row.get("dataflow_id"),
                    "generated_at_utc": row.get("generated_at_utc"),
                    "owner": row.get("owner"),
                    "database_type": row.get("database_type"),
                    "action_count": row.get("action_count"),
                    "has_datascience_tiles": row.get("has_datascience_tiles"),
                    "schema_version": row.get("schema_version"),
                }
            )

        return summaries
