"""MagicETL_Dataflow — subclass of DomoDataflow for Magic ETL dataflows."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...routes.dataflow import (
    magic_etl_tile_documentation as dataflow_routes_magic_etl_tile_documentation,
)
from ...utils.logging.colored_logger import get_colored_logger
from .core import DomoDataflow

logger = get_colored_logger()

__all__ = ["MagicETL_Dataflow"]


@dataclass
class MagicETL_Dataflow(DomoDataflow, database_type="MAGIC"):
    """DomoDataflow subclass for Magic ETL (databaseType == "MAGIC") dataflows.

    Adds Magic ETL-specific functionality, most notably `instructions` which
    fetches the full tile/function reference from the Domo expression-docs API.
    """

    @staticmethod
    def _is_magic_etl(obj: dict) -> bool:
        """Return True when the raw dataflow API response represents a Magic ETL dataflow.

        The discriminator is the ``databaseType`` field returned by
        ``GET /api/dataprocessing/v1/dataflows/{id}``.  Magic ETL dataflows
        carry a value of ``"MAGIC"`` (case-insensitive).
        """
        return obj.get("databaseType", "").upper() == "MAGIC"

    async def instructions(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        pin_version: str | None = None,  # 'v2', 'v1', or None for auto
        **context_kwargs,
    ):
        """Retrieve the Magic ETL tile/function reference for this instance's Domo instance.

        Calls v2 endpoint by default, falls back to v1 if unavailable (non-auth errors).
        Logs a warning if fallback is used. Raises if both fail.

        Args:
            return_raw: Return the raw ``ResponseGetData`` object instead of the
                parsed response body.
            debug_api: Enable API debugging output.
            debug_num_stacks_to_drop: Stack frames to drop in debug logging.
            session: Optional ``httpx.AsyncClient`` to reuse.
            context: ``RouteContext`` for request configuration.
            pin_version: 'v2', 'v1', or None for auto-fallback.
            **context_kwargs: Additional context parameters.

        Returns:
            Parsed tile documentation (list / dict) when ``return_raw=False``,
            or the ``ResponseGetData`` object when ``return_raw=True``.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        # Allow pinning version for explicit calls
        if pin_version == "v1":
            res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation_v1(
                auth=self.auth,
                context=context,
            )
            if return_raw:
                return res
            return res.response
        if pin_version == "v2":
            res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation(
                auth=self.auth,
                context=context,
            )
            if return_raw:
                return res
            return res.response

        # Default: try v2, fallback to v1 if non-auth error
        try:
            res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation(
                auth=self.auth,
                context=context,
            )
            if return_raw:
                return res
            return res.response
        except DomoError as e:
            # Only fallback if not auth error
            if e.status in {401, 403}:
                raise
            await logger.warning(
                f"Falling back to v1 expression-docs endpoint due to: {e}"
            )
            try:
                res = await dataflow_routes_magic_etl_tile_documentation.get_magic_etl_tile_documentation_v1(
                    auth=self.auth,
                    context=context,
                )
                if return_raw:
                    return res
                return res.response
            except DomoError as e2:
                raise RuntimeError(  # noqa: B904
                    f"Both v2 and v1 expression-docs endpoints failed: v2 error: {e}, v1 error: {e2}"
                )
