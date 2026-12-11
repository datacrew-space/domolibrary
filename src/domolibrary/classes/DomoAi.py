"""User-friendly wrappers for the Domo AI Service Layer routes."""

__all__ = ["DomoAi"]

import httpx

from ..auth.base import DomoAuth
from ..client.context import RouteContext
from ..routes import ai as ai_routes


class DomoAi:
    """Delegates Domo AI service calls to the ai routes module."""

    @classmethod
    async def run_image_to_text(
        cls,
        auth: DomoAuth,
        image_data: str,
        media_type: str = "image/png",
        text_input: str | None = None,
        system_prompt: str | None = None,
        model: str = "domo.domo_ai.domogpt-chat-medium-v1.1:anthropic",
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Extract text from an image using the Domo AI Image to Text model."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.run_image_to_text(
            auth=auth,
            image_data=image_data,
            media_type=media_type,
            text_input=text_input,
            system_prompt=system_prompt,
            model=model,
            context=context,
        )
        if return_raw:
            return res
        return res.response.get("output")

    # ------------------------------------------------------------------
    # ML Models
    # ------------------------------------------------------------------

    @classmethod
    async def delete_ml_model(
        cls,
        auth: DomoAuth,
        model_id: str,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete an ML model by ID."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.delete_ml_model(
            auth=auth, model_id=model_id, return_raw=return_raw, context=context
        )

    @classmethod
    async def get_ml_model_by_id(
        cls,
        auth: DomoAuth,
        model_id: str,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve an ML model by ID."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_ml_model_by_id(
            auth=auth, model_id=model_id, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def update_ml_model_ownership(
        cls,
        auth: DomoAuth,
        model_id: str,
        user_id: int,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Transfer ownership of an ML model to a different user."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.update_ml_model_ownership(
            auth=auth,
            model_id=model_id,
            user_id=user_id,
            return_raw=return_raw,
            context=context,
        )

    @classmethod
    async def search_ml_models(
        cls,
        auth: DomoAuth,
        body: dict | None = None,
        limit: int = 50,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """List or search ML models."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.search_ml_models(
            auth=auth, body=body, limit=limit, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def update_ml_model(
        cls,
        auth: DomoAuth,
        model_id: str,
        body: dict | None = None,
        name: str | None = None,
        description: str | None = None,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update an ML model."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.update_ml_model(
            auth=auth,
            model_id=model_id,
            body=body,
            name=name,
            description=description,
            return_raw=return_raw,
            context=context,
        )

    # ------------------------------------------------------------------
    # ML Projects
    # ------------------------------------------------------------------

    @classmethod
    async def delete_ml_project(
        cls,
        auth: DomoAuth,
        project_id: str,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete an ML project by ID."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.delete_ml_project(
            auth=auth, project_id=project_id, return_raw=return_raw, context=context
        )

    @classmethod
    async def get_ml_project_by_id(
        cls,
        auth: DomoAuth,
        project_id: str,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve an ML project by ID."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_ml_project_by_id(
            auth=auth, project_id=project_id, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def update_ml_project_ownership(
        cls,
        auth: DomoAuth,
        project_id: str,
        user_id: int,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Transfer ownership of an ML project to a different user."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.update_ml_project_ownership(
            auth=auth,
            project_id=project_id,
            user_id=user_id,
            return_raw=return_raw,
            context=context,
        )

    @classmethod
    async def search_ml_projects(
        cls,
        auth: DomoAuth,
        body: dict | None = None,
        limit: int = 50,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """List or search ML projects."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.search_ml_projects(
            auth=auth, body=body, limit=limit, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def update_ml_project(
        cls,
        auth: DomoAuth,
        project_id: str,
        body: dict | None = None,
        name: str | None = None,
        description: str | None = None,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update an ML project."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.update_ml_project(
            auth=auth,
            project_id=project_id,
            body=body,
            name=name,
            description=description,
            return_raw=return_raw,
            context=context,
        )

    # ------------------------------------------------------------------
    # AI Service Layer — Sessions & Settings
    # ------------------------------------------------------------------

    @classmethod
    async def get_ai_session(
        cls,
        auth: DomoAuth,
        session_id: str,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve an AI session by ID."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_ai_session(
            auth=auth, session_id=session_id, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def get_ai_session_context(
        cls,
        auth: DomoAuth,
        session_id: str,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve the context for an AI session."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_ai_session_context(
            auth=auth, session_id=session_id, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def get_ai_settings(
        cls,
        auth: DomoAuth,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve the general AI service settings."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_ai_settings(
            auth=auth, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    # ------------------------------------------------------------------
    # AI Service Layer — Assistant
    # ------------------------------------------------------------------

    @classmethod
    async def create_app_with_catalyst(
        cls,
        auth: DomoAuth,
        text_input: str,
        session_id: str | None = None,
        datasource_ids: list[str] | None = None,
        card_ids: list[str] | None = None,
        page_ids: list[str] | None = None,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Generate a Domo app using App Catalyst (AI assistant streaming)."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.create_app_with_catalyst(
            auth=auth,
            text_input=text_input,
            session_id=session_id,
            datasource_ids=datasource_ids,
            card_ids=card_ids,
            page_ids=page_ids,
            return_raw=return_raw,
            context=context,
        )

    @classmethod
    async def ask_chat(
        cls,
        auth: DomoAuth,
        text_input: str,
        session_id: str | None = None,
        datasource_ids: list[str] | None = None,
        card_ids: list[str] | None = None,
        page_ids: list[str] | None = None,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Ask a question via the Domo Basic AI Assistant (streaming)."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        return await ai_routes.ask_chat(
            auth=auth,
            text_input=text_input,
            session_id=session_id,
            datasource_ids=datasource_ids,
            card_ids=card_ids,
            page_ids=page_ids,
            return_raw=return_raw,
            context=context,
        )

    # ------------------------------------------------------------------
    # AI Service Layer — Settings/Models (Forecasting & Image)
    # ------------------------------------------------------------------

    @classmethod
    async def get_forecasting_models(
        cls,
        auth: DomoAuth,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """List available forecasting AI models."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_forecasting_models(
            auth=auth, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def get_forecasting_default_model(
        cls,
        auth: DomoAuth,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get the default forecasting AI model."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_forecasting_default_model(
            auth=auth, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def get_image_models(
        cls,
        auth: DomoAuth,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """List available image-to-text AI models."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_image_models(
            auth=auth, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response

    @classmethod
    async def get_image_default_model(
        cls,
        auth: DomoAuth,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get the default image-to-text AI model."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=cls.__name__,
            **context_kwargs,
        )
        res = await ai_routes.get_image_default_model(
            auth=auth, return_raw=True, context=context
        )
        if return_raw:
            return res
        return res.response
