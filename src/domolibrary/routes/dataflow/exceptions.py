"""Dataflow route exceptions."""

from __future__ import annotations

from ...base.exceptions import RouteError
from ...client import response as rgd


class GET_Dataflow_Error(RouteError):
    def __init__(self, res: rgd.ResponseGetData):
        super().__init__(res=res)


class CRUD_Dataflow_Error(RouteError):
    def __init__(self, res: rgd.ResponseGetData):
        super().__init__(res=res)


class MagicETLTileDocumentation_GET_Error(RouteError):
    def __init__(self, res: rgd.ResponseGetData, message: str | None = None):
        super().__init__(res=res, message=message)
