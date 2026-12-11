__all__ = ["AppDbCollection", "AppDbCollections", "AppDbDocument", "to_dict"]

import asyncio
import datetime as dt
import numbers
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

from ..auth.base import DomoAuth
from ..base.entities import DomoEntity, DomoManager
from ..client.context import RouteContext
from ..routes.appdb import collections as appdb_routes_collections
from ..routes.appdb import datastores as appdb_routes_datastores
from ..routes.appdb import documents as appdb_routes_documents
from ..routes.appdb import exceptions as appdb_routes_exceptions
from ..utils import chunk_execution as dmce
from ..utils import convert as dlcv
from ..utils.logging.colored_logger import get_colored_logger

logger = get_colored_logger()


def to_dict(value):
    if hasattr(value, "to_dict"):
        return value.to_dict()

    if isinstance(value, dict):
        return {key: to_dict(v) for key, v in value.items()}

    if isinstance(value, list):
        return [to_dict(v) for v in value]

    if isinstance(value, numbers.Number):
        return value

    return str(value)


@dataclass
class AppDbDocument(DomoEntity):
    auth: DomoAuth | None = field(repr=False)
    id: str | None = None
    raw: dict = field(repr=False, default_factory=dict)

    created_on_dt: datetime | None = None
    updated_on_dt: datetime | None = None
    content: dict | None = None  # the actual content of a document
    collection_id: str | None = None
    identity_columns: list[str] | None = (
        None  # columns in the content that can be referenced for upsert
    )

    def to_dict(self, custom_content_to_dict_fn: Callable | None = None):
        self.update_config()

        s = {"id": self.id, "collectionId": self.collection_id}

        if custom_content_to_dict_fn:
            s.update({"content": custom_content_to_dict_fn(self.content)})

        else:
            for key, value in self.__dict__.items():
                if key.startswith("_") or key in ["auth"]:
                    continue

                s.update({key: to_dict(value)})

        return s

    def _test_identity(self, other):
        # No identity columns defined so cannot be equal
        if not self.identity_columns:
            return False

        return all(
            getattr(self, col) == getattr(other, col) for col in self.identity_columns
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AppDbDocument):
            return False

        if self.__class__.__name__ != other.__class__.__name__:
            return False

        if self._test_identity(other):
            return True

        return self.id == other.id

    def __hash__(self) -> int:
        """Hash by class name only: ``__eq__`` can match different ids by identity columns."""
        return hash(self.__class__.__name__)

    @classmethod
    def from_dict(
        cls,
        auth: DomoAuth,
        content,
        identity_columns,
        new_cls=None,
        collection_id=None,
        document_id=None,
        metadata=None,
        created_on_dt=None,
        updated_on_dt=None,
    ):
        new_cls = new_cls or cls

        if metadata:
            collection_id = metadata.pop("collectionId")

            created_on_dt = dlcv.convert_string_to_datetime(metadata.pop("createdOn"))

            updated_on_dt = dlcv.convert_string_to_datetime(metadata.pop("updatedOn"))
            document_id = metadata["id"]

        return new_cls(
            auth=auth,
            id=document_id,
            created_on_dt=created_on_dt,
            updated_on_dt=updated_on_dt,
            content=content,
            collection_id=collection_id,
            identity_columns=identity_columns or [],
        )

    @classmethod
    async def create_document(
        cls,
        content: dict,
        collection_id: str,
        auth: DomoAuth,
        session: httpx.AsyncClient,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.create_document(
            auth=auth,
            collection_id=collection_id,
            content=content,
            context=context,
        )

        if return_raw:
            return res

        return await cls.get_by_id(
            collection_id=collection_id,
            document_id=res.response["id"],
            auth=auth,
            context=context,
        )

    async def update_document(
        self,
        content: dict | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.update_document(
            auth=self.auth,
            collection_id=self.collection_id,
            document_id=self.id,
            content=content or self.to_dict()["content"],
            context=context,
        )

        if return_raw:
            return res

        return await AppDbDocument.get_by_id(
            collection_id=self.collection_id,
            document_id=self.id,
            auth=self.auth,
            context=context,
        )

    async def delete_document(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.delete_document(
            auth=self.auth,
            collection_id=self.collection_id,
            document_id=self.id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def create_documents_bulk(
        cls,
        auth: DomoAuth,
        collection_id: str,
        documents: list[dict[str, Any]],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.create_documents_bulk(
            auth=auth,
            collection_id=collection_id,
            documents=documents,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def delete_documents_bulk(
        cls,
        auth: DomoAuth,
        collection_id: str,
        document_ids: list[str],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.delete_documents_bulk(
            auth=auth,
            collection_id=collection_id,
            document_ids=document_ids,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def upsert_documents_bulk(
        cls,
        auth: DomoAuth,
        collection_id: str,
        documents: list[dict[str, Any]],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.upsert_documents_bulk(
            auth=auth,
            collection_id=collection_id,
            documents=documents,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def import_documents(
        cls,
        auth: DomoAuth,
        collection_id: str,
        documents: list[dict[str, Any]],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.import_documents(
            auth=auth,
            collection_id=collection_id,
            documents=documents,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def update_documents_bulk(
        cls,
        auth: DomoAuth,
        collection_id: str,
        body: dict[str, Any],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.update_documents_bulk(
            auth=auth,
            collection_id=collection_id,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def download_documents(
        cls,
        auth: DomoAuth,
        collection_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.download_documents(
            auth=auth,
            collection_id=collection_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    @classmethod
    async def upsert(
        cls,
        auth: DomoAuth,
        collection_id: str,
        content: dict,
        identity_columns: list[str],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 3,
        return_raw: bool = False,
    ):
        domo_doc = None

        domo_collection = await AppDbCollection.get_by_id(
            auth=auth, collection_id=collection_id, return_raw=False
        )

        if domo_collection.domo_documents:
            domo_doc = next(
                (
                    doc
                    for doc in domo_collection.domo_documents
                    if all(
                        doc.content.get(col) == content.get(col)
                        for col in identity_columns
                    )
                ),
                None,
            )

        if domo_doc:
            await logger.info(
                f"Updating document in collection {collection_id} (id: {domo_doc.id}) "
                f"because document with matching identity columns already exists"
            )

            return await domo_doc.update_document(
                content=content,
                debug_api=debug_api,
                debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                session=session,
                return_raw=return_raw,
            )

        await logger.info(
            f"Creating document in collection {collection_id} because no existing document found"
        )

        return await cls.create_document(
            content=content,
            collection_id=collection_id,
            auth=auth,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            session=session,
            return_raw=return_raw,
        )

    @classmethod
    def _from_api(
        cls,
        auth: DomoAuth,
        obj,
        identity_columns: list[str] | None = None,
    ):
        content = obj.pop("content")

        return cls.from_dict(
            auth=auth,
            content=content,
            new_cls=cls,
            identity_columns=identity_columns,
            metadata=obj,
        )

    @classmethod
    def from_json(
        cls,
        auth: DomoAuth,
        collection_id: str,
        content: dict,
        identity_columns: list[str] | None = None,
    ):
        return cls.from_dict(
            auth=auth,
            content=content,
            new_cls=cls,
            identity_columns=identity_columns,
            collection_id=collection_id,
        )

    def update_config(self):
        self.content = {
            key: value
            for key, value in self.__dict__.items()
            if key not in ["auth", "content"] and not key.startswith("_")
        }
        return self.content

    @property
    def display_url(self) -> str:
        """Datastores API address of this resource.

        AppDb has no Domo UI page we can ground in this repo, so this is the API URL.
        """
        return (
            f"https://{self.auth.domo_instance}.domo.com/api/datastores/v1/"
            f"collections/{self.collection_id}/documents/{self.id}"
        )

    async def refresh(self, **kwargs):
        """Reload this document; the base refresh() does not know the collection."""
        return await super().refresh(collection_id=self.collection_id, **kwargs)

    @classmethod
    async def get_entity_by_id(
        cls,
        auth: DomoAuth,
        entity_id: str,
        *,
        collection_id: str,
        **kwargs,
    ):
        """Fetch a document by id. A document lives in a collection, so ``collection_id`` is required."""
        return await cls.get_by_id(
            collection_id=collection_id,
            document_id=entity_id,
            auth=auth,
            **kwargs,
        )

    @classmethod
    async def get_by_id(
        cls,
        collection_id: str,
        document_id: str,
        auth: DomoAuth,
        identity_columns: list[str] | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_documents.get_collection_document_by_id(
            auth=auth,
            collection_id=collection_id,
            document_id=document_id,
            context=context,
        )

        if return_raw:
            return res

        return cls._from_api(
            auth=auth,
            obj=res.response,
            identity_columns=identity_columns or [],
        )


@dataclass
class AppDbCollection(DomoEntity):
    auth: DomoAuth = field(repr=False)
    id: str
    name: str

    created_on_dt: dt.datetime
    updated_on_dt: dt.datetime

    schema: dict

    domo_documents: list[AppDbDocument] = None

    @classmethod
    def from_dict(cls, auth, obj):
        return cls(
            auth=auth,
            id=obj["id"],
            name=obj["name"],
            created_on_dt=dlcv.convert_string_to_datetime(obj["createdOn"]),
            updated_on_dt=dlcv.convert_string_to_datetime(obj["updatedOn"]),
            schema=obj["schema"],
            raw=obj,
        )

    @property
    def display_url(self) -> str:
        """Datastores API address of this resource.

        AppDb has no Domo UI page we can ground in this repo, so this is the API URL.
        """
        return (
            f"https://{self.auth.domo_instance}.domo.com/api/datastores/v1/"
            f"collections/{self.id}"
        )

    @classmethod
    async def get_entity_by_id(cls, auth: DomoAuth, entity_id: str, **kwargs):
        """Fetch a collection by id (the base-class refresh() hook)."""
        return await cls.get_by_id(auth=auth, collection_id=entity_id, **kwargs)

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        collection_id: str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.get_collection_by_id(
            auth=auth,
            collection_id=collection_id,
            context=context,
        )

        if return_raw:
            return res

        return cls.from_dict(auth=auth, obj=res.response)

    async def delete(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.delete_collection(
            auth=self.auth,
            collection_id=self.id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def update(
        self,
        body: dict,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.update_collection(
            auth=self.auth,
            collection_id=self.id,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def share_collection(
        self,
        domo_user: Any = None,
        domo_group: Any = None,
        permission: appdb_routes_collections.Collection_Permission_Enum = appdb_routes_collections.Collection_Permission_Enum.READ_CONTENT,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(context=context, **context_kwargs)

        return await appdb_routes_collections.modify_collection_permissions(
            collection_id=self.id,
            user_id=(domo_user and domo_user.id)
            or (await self.auth.who_am_i()).response["id"],
            group_id=domo_group and domo_group.id,
            permission=permission,
            auth=self.auth,
            context=context,
        )

    async def query_documents(
        self,
        query: dict | None = None,
        return_raw: bool = False,
        try_auto_share: bool = False,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        documents = []
        loop_retry = 0
        while loop_retry <= 1 and not documents:
            try:
                res = await appdb_routes_documents.get_documents_from_collection(
                    auth=self.auth,
                    collection_id=self.id,
                    query=query,
                    context=context,
                )

                documents = res.response

            except appdb_routes_exceptions.AppDb_GET_Error as e:
                if try_auto_share:
                    await self.share_collection(context=context)
                    await asyncio.sleep(2)

                loop_retry += 1

                if loop_retry > 1:
                    raise e

            if return_raw:
                return res

            self.domo_documents = await dmce.gather_with_concurrency(
                *[
                    AppDbDocument.get_by_id(
                        collection_id=self.id,
                        document_id=doc["id"],
                        auth=self.auth,
                        context=context,
                    )
                    for doc in documents
                ],
                n=60,
            )

            return self.domo_documents

        if return_raw:
            return res

        self.domo_documents = await dmce.gather_with_concurrency(
            *[
                AppDbDocument.get_by_id(
                    collection_id=self.id, document_id=doc["id"], auth=self.auth
                )
                for doc in documents
            ],
            n=60,
        )

        return self.domo_documents

    async def upsert_document(
        self,
        content: dict,
        identity_columns: list[str],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 3,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
        )

        domo_doc = None

        query = {f"content.{col}": content[col] for col in identity_columns}

        res = await self.query_documents(query=query, context=context)

        domo_doc = res[0] if res and len(res) > 0 else None

        if not domo_doc:
            await logger.info(
                f"Creating new document in collection {self.id} with identity columns {identity_columns}"
            )
            return await AppDbDocument.create_document(
                content=content,
                collection_id=self.id,
                auth=self.auth,
                session=session,
                debug_api=debug_api,
                debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                return_raw=return_raw,
            )

        await logger.info(
            f"Updating document in collection {self.id} with identity columns {identity_columns}"
        )
        return await domo_doc.update_document(
            session=session, content=content, debug_api=debug_api, return_raw=return_raw
        )


@dataclass
class AppDbCollections(DomoManager):
    collections: list[AppDbCollection] | None = field(default=None)

    async def get(
        self, datastore_id: str | None = None, **kwargs
    ) -> list[AppDbCollection]:
        """Fetch the collections (optionally of one datastore) and store them on ``self.collections``.

        Raises:
            TypeError: if ``return_raw`` is passed; use ``get_collections`` for raw responses.
        """
        if "return_raw" in kwargs:
            raise TypeError(
                "get() returns collections; use get_collections(return_raw=True) for the raw response"
            )
        self.collections = await self.get_collections(
            datastore_id=datastore_id, **kwargs
        )
        return self.collections

    async def get_datastores(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_datastores.get_datastores(
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def get_datastore_by_id(
        self,
        datastore_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_datastores.get_datastore_by_id(
            auth=self.auth,
            datastore_id=datastore_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def create_datastore(
        self,
        datastore_name: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_datastores.create_datastore(
            auth=self.auth,
            datastore_name=datastore_name,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def delete_datastore(
        self,
        datastore_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_datastores.delete_datastore(
            auth=self.auth,
            datastore_id=datastore_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def update_datastore(
        self,
        datastore_id: str,
        body: dict,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_datastores.update_datastore(
            auth=self.auth,
            datastore_id=datastore_id,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def get_datastore_cards(
        self,
        datastore_ids: list[str],
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_datastores.get_datastore_cards(
            auth=self.auth,
            datastore_ids=datastore_ids,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def get_collections(
        self,
        datastore_id: str | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.get_collections(
            auth=self.auth,
            datastore_id=datastore_id,
            context=context,
        )

        if return_raw:
            return res

        return await dmce.gather_with_concurrency(
            *[
                AppDbCollection.get_by_id(
                    collection_id=obj["id"], auth=self.auth, context=context
                )
                for obj in res.response
            ],
            n=10,
        )

    async def create_collection(
        self,
        datastore_id: str,
        collection_name: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.create_collection(
            auth=self.auth,
            datastore_id=datastore_id,
            collection_name=collection_name,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def delete_collection(
        self,
        collection_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.delete_collection(
            auth=self.auth,
            collection_id=collection_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def update_collection(
        self,
        collection_id: str,
        body: dict,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.update_collection(
            auth=self.auth,
            collection_id=collection_id,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def get_collection_permissions(
        self,
        collection_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.get_collection_permissions(
            auth=self.auth,
            collection_id=collection_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def remove_collection_access(
        self,
        collection_id: str,
        entity_type: str,
        entity_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.remove_collection_access(
            auth=self.auth,
            collection_id=collection_id,
            entity_type=entity_type,
            entity_id=entity_id,
            context=context,
        )

        if return_raw:
            return res

        return res.response

    async def validate_collection(
        self,
        body: dict,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 1,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await appdb_routes_collections.validate_collection(
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return res.response
