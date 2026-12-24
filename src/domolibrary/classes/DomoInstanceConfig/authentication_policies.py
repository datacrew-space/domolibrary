"""Authentication policy management for Domo instance configuration."""

__all__ = ["PasswordPolicies"]

from dataclasses import dataclass, field

import httpx

from ...auth.base import DomoAuth
from ...client.context import RouteContext
from ...routes.instance_config import authentication_policies as auth_policy_routes


@dataclass
class PasswordPolicies:
    """Manages password-related policies for a Domo instance.

    Wraps the following policies via the customer-states API:
    - ``domo.policy.password_reuse_history``: Number of previous passwords
      remembered (0 = disabled).
    - ``domo.policy.password_expiration``: Days before a password expires
      (0 = never expires, 365 = annual).

    Attributes:
        auth: Authentication object for API requests
        password_reuse_history: Cached reuse-history value (int or None)
        password_expiration: Cached expiration-days value (int or None)
    """

    auth: DomoAuth = field(repr=False)
    password_reuse_history: int | None = field(default=None)
    password_expiration: int | None = field(default=None)

    # ------------------------------------------------------------------
    # Password reuse history
    # ------------------------------------------------------------------

    async def get_password_reuse_history(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Fetch the current password reuse history setting and cache it.

        Args:
            debug_api: Log raw API requests/responses.
            session: Optional shared httpx session.
            return_raw: Return the raw ``ResponseGetData`` object.
            context: Optional ``RouteContext``.

        Returns:
            The ``PasswordPolicies`` instance (self) with
            ``password_reuse_history`` populated, or a raw
            ``ResponseGetData`` when *return_raw* is ``True``.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        res = await auth_policy_routes.get_password_reuse_history(
            auth=self.auth,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.password_reuse_history = res.response
        return self

    async def set_password_reuse_history(
        self,
        history_count: int,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Set the password reuse history policy.

        Args:
            history_count: Number of previous passwords to remember (0 = disabled).
            debug_api: Log raw API requests/responses.
            session: Optional shared httpx session.
            return_raw: Return the raw ``ResponseGetData`` object.
            context: Optional ``RouteContext``.

        Returns:
            The ``PasswordPolicies`` instance (self) with
            ``password_reuse_history`` updated, or a raw
            ``ResponseGetData`` when *return_raw* is ``True``.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        res = await auth_policy_routes.set_password_reuse_history(
            auth=self.auth,
            history_count=history_count,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.password_reuse_history = res.response
        return self

    async def toggle_password_reuse_history(
        self,
        is_enable_history: bool,
        history_count: int = 10,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Enable or disable password reuse history checking.

        Args:
            is_enable_history: ``True`` to enable (using *history_count*),
                ``False`` to disable (sets count to 0).
            history_count: Passwords to remember when enabling (default: 10).
            debug_api: Log raw API requests/responses.
            session: Optional shared httpx session.
            return_raw: Return the raw ``ResponseGetData`` object.
            context: Optional ``RouteContext``.

        Returns:
            The ``PasswordPolicies`` instance (self).
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        res = await auth_policy_routes.toggle_password_reuse_history(
            auth=self.auth,
            is_enable_history=is_enable_history,
            history_count=history_count,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.password_reuse_history = res.response
        return self

    # ------------------------------------------------------------------
    # Password expiration
    # ------------------------------------------------------------------

    async def get_password_expiration(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Fetch the current password expiration setting and cache it.

        Args:
            debug_api: Log raw API requests/responses.
            session: Optional shared httpx session.
            return_raw: Return the raw ``ResponseGetData`` object.
            context: Optional ``RouteContext``.

        Returns:
            The ``PasswordPolicies`` instance (self) with
            ``password_expiration`` populated, or a raw
            ``ResponseGetData`` when *return_raw* is ``True``.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        res = await auth_policy_routes.get_password_expiration(
            auth=self.auth,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.password_expiration = res.response
        return self

    async def set_password_expiration(
        self,
        expiration_days: int,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Set the password expiration policy.

        Args:
            expiration_days: Days before passwords expire.
                Use ``0`` to disable, ``365`` for annual expiration.
            debug_api: Log raw API requests/responses.
            session: Optional shared httpx session.
            return_raw: Return the raw ``ResponseGetData`` object.
            context: Optional ``RouteContext``.

        Returns:
            The ``PasswordPolicies`` instance (self) with
            ``password_expiration`` updated, or a raw
            ``ResponseGetData`` when *return_raw* is ``True``.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        res = await auth_policy_routes.set_password_expiration(
            auth=self.auth,
            expiration_days=expiration_days,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.password_expiration = res.response
        return self

    # ------------------------------------------------------------------
    # Convenience: fetch both policies at once
    # ------------------------------------------------------------------

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Fetch both password policies and cache them.

        Returns:
            The ``PasswordPolicies`` instance (self).
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        await self.get_password_reuse_history(context=context)
        await self.get_password_expiration(context=context)
        return self
