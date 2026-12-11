"""
Objectives Route Exception Classes

This module contains all exception classes used by objectives (goals) route
functions, including objectives, key results, tags, and tag categories.

Exception Classes:
    Objectives_GET_Error: Raised when objective retrieval operations fail
    Objectives_CRUD_Error: Raised when objective create/update/delete operations fail
    Objectives_CreateParams_Error: Raised when objective creation parameters are invalid
    KeyResult_GET_Error: Raised when key result retrieval operations fail
    KeyResult_CRUD_Error: Raised when key result create/update/delete operations fail
    Tag_CRUD_Error: Raised when tag create/update/delete operations fail
    Category_CRUD_Error: Raised when tag category create/update/delete operations fail
"""

from __future__ import annotations

from ...base.exceptions import RouteError


class Objectives_GET_Error(RouteError):
    """Raised when objective retrieval operations fail."""

    def __init__(self, objective_id: str | None = None, res=None, **kwargs):
        super().__init__(
            message="Objective retrieval failed",
            entity_id=objective_id,
            res=res,
            **kwargs,
        )


class Objectives_CRUD_Error(RouteError):
    """Raised when objective create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str = "CRUD",
        objective_id: str | None = None,
        res=None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            message = f"Objective {operation} operation failed"
        super().__init__(message=message, entity_id=objective_id, res=res, **kwargs)


class Objectives_CreateParams_Error(RouteError):
    """Raised when objective creation parameters are invalid."""

    def __init__(self, message: str, **kwargs):
        super().__init__(message=message, **kwargs)


class KeyResult_GET_Error(RouteError):
    """Raised when key result retrieval operations fail."""

    def __init__(self, key_result_id: str | None = None, res=None, **kwargs):
        super().__init__(
            message="Key result retrieval failed",
            entity_id=key_result_id,
            res=res,
            **kwargs,
        )


class KeyResult_CRUD_Error(RouteError):
    """Raised when key result create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str = "CRUD",
        key_result_id: str | None = None,
        res=None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            message = f"Key result {operation} operation failed"
        super().__init__(message=message, entity_id=key_result_id, res=res, **kwargs)


class Tag_CRUD_Error(RouteError):
    """Raised when objective tag create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str = "CRUD",
        tag_id: str | None = None,
        res=None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            message = f"Objective tag {operation} operation failed"
        super().__init__(message=message, entity_id=tag_id, res=res, **kwargs)


class Category_CRUD_Error(RouteError):
    """Raised when objective tag category create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str = "CRUD",
        category_id: str | None = None,
        res=None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            message = f"Objective tag category {operation} operation failed"
        super().__init__(message=message, entity_id=category_id, res=res, **kwargs)
