"""Structural types the request pipeline needs from the layers around it.

`domolibrary.auth` calls the auth routes, and those routes call
`domolibrary.client.get_data`. The pipeline therefore describes the auth object
it is handed here, instead of importing `domolibrary.auth`.
"""

from typing import Any, Protocol

import httpx

__all__ = ["AuthProtocol"]


class AuthProtocol(Protocol):
    """What `get_data` reads from an auth object; `DomoAuth` satisfies it."""

    domo_instance: str
    token: str | None
    _cached_session: httpx.AsyncClient | None

    @property
    def auth_header(self) -> dict: ...

    async def get_auth_token(self, *args: Any, **kwargs: Any) -> str: ...
