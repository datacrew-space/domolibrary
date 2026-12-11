from __future__ import annotations

import json
from enum import Enum
from typing import TypedDict

from ..auth.base import DomoAuth
from ..base.base import DomoEnumMixin
from ..base.exceptions import RouteError
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..utils import enums as dmue
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor

__all__ = [
    "AICRUDError",
    "AIGETError",
    "ColumnsDict",
    "DataDictionary_ColumnsDict",
    "ask_chat",
    # AI Service Layer — Assistant
    "create_app_with_catalyst",
    "create_dataset_ai_readiness",
    # ML Models
    "delete_ml_model",
    # ML Projects
    "delete_ml_project",
    "generate_chat_body",
    "generate_image_to_text_body",
    "generate_summarize_body",
    # AI Service Layer — Sessions & Settings
    "get_ai_session",
    "get_ai_session_context",
    "get_ai_settings",
    "get_dataset_ai_readiness",
    "get_forecasting_default_model",
    # AI Service Layer — Settings/Models
    "get_forecasting_models",
    "get_image_default_model",
    "get_image_models",
    "get_ml_model_by_id",
    "get_ml_project_by_id",
    "llm_summarize_text",
    "run_image_to_text",
    "search_ml_models",
    "search_ml_projects",
    "update_dataset_ai_readiness",
    "update_ml_model",
    "update_ml_model_ownership",
    "update_ml_project",
    "update_ml_project_ownership",
]


class AIGETError(RouteError):
    """Raised when AI service retrieval operations fail."""

    def __init__(self, message: str | None = None, res=None, **kwargs):
        super().__init__(
            message=message or "AI service retrieval failed",
            res=res,
            **kwargs,
        )


class AICRUDError(RouteError):
    """Raised when AI service create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or f"AI service {operation} failed",
            res=res,
            **kwargs,
        )


def generate_chat_body(
    text_input: str, model: str = "domo.domo_ai.domogpt-chat-medium-v1.1:anthropic"
) -> dict:
    """Build a `/text/generation` body.

    WARNING: model availability is PER-INSTANCE. This default 404s on
    `a second test instance` (`DS-0043 "ML Model does not exist or access denied"`);
    `domo.domo_ai.domogpt-medium-v2.2:anthropic` works there. Resolve the model
    at runtime — never ship a hardcoded default to another tenant.

    Structured output: add `responseFormat` (spec: `JsonResponseFormat` in
    `/openapi/product/AI-Services.yaml`)::

        body["responseFormat"] = {"type": "JSON", "schema": {...json schema...}}

    `type` is UPPERCASE `"JSON"`. Confirmed by elimination — `json`,
    `json_schema`, `JSON_OBJECT`, `object` all 400. Returns 200 with
    `choices[0].output` as a schema-conforming JSON string.
    """
    return {
        "input": text_input,
        "promptTemplate": {"template": "${input}"},
        "model": model,
    }


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def llm_generate_text(
    text_input: str,
    auth: DomoAuth,
    chat_body: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """POST /api/ai/v1/text/generation.

    Pass `chat_body` to override the default (see `generate_chat_body` for the
    per-instance model trap and the `responseFormat` structured-output shape).

    Debug tip — the status code tells you which half is wrong:
      400 = field name recognised, value rejected
      404 = field name unrecognised, fell through to model lookup (`DS-0043`)
    """
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/text/generation"

    body = chat_body or generate_chat_body(text_input=text_input)

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise AICRUDError(operation="generate text", res=res)

    res.response["output"] = res.response["choices"][0]["output"]

    return res


class OutputStyleEnum(DomoEnumMixin, Enum):
    BULLETED = "BULLETED"
    NUMBERED = "Numbered"
    PARAGRAPH = "PARAGRAPH"


def generate_summarize_body(
    text_input: str,
    summary_length: int = 100,
    output_style: str = "BULLETED",
    system_prompt: str = "You are a helpful assistant that writes concise summaries",
    model: str = "domo.domo_ai.domogpt-summarize-v1:anthropic",
) -> dict:
    text_input = text_input if isinstance(text_input, str) else json.dumps(text_input)

    return {
        "input": text_input,
        "system": system_prompt,
        "promptTemplate": {
            "template": f"Write a {summary_length} summary of the following text. With {output_style} output.  Do not include a preamble. \nTEXT_TO_SUMMARIZE: {text_input} \nCONCISE SUMMARY:",
        },
        "model": model,
        "outputStyle": output_style,
        "outputWordLength": {"max": summary_length},
    }


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def llm_summarize_text(
    text_input: str,
    auth: DomoAuth,
    system_prompt: str | None = None,
    summary_length: int = 100,
    output_style: OutputStyleEnum = OutputStyleEnum.BULLETED,
    summary_body: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    output_style = dmue.normalize_enum(output_style)

    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/text/summarize"

    body = summary_body or generate_summarize_body(
        text_input=text_input,
        system_prompt=system_prompt,
        output_style=output_style,
        summary_length=summary_length,
    )

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise AICRUDError(operation="summarize text", res=res)

    res.response["ouptput"] = res.response["choices"][0]["output"]

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_dataset_ai_readiness(
    auth: DomoAuth,
    dataset_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/readiness/v1/data-dictionary/dataset/{dataset_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise AIGETError(res=res, entity_id=dataset_id)

    return res


class DataDictionary_ColumnsDict(TypedDict):
    name: str
    description: str
    synonyms: list[str]
    subType: str
    agentEnabled: bool
    beastmodeId: str


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_dataset_ai_readiness(
    auth: DomoAuth,
    dataset_id: str,
    dictionary_name: str,
    description: str | None = None,
    columns: list[DataDictionary_ColumnsDict] | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    body = {
        "datasetId": dataset_id,
        "name": dictionary_name,
        "description": description,
        "unitOfAnalysis": "",
        "columns": columns or [],
    }

    url = f"https://{auth.domo_instance}.domo.com/api/ai/readiness/v1/data-dictionary/dataset/{dataset_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise AICRUDError(operation="create", res=res, entity_id=dataset_id)

    return res


class ColumnsDict(TypedDict):
    name: str
    description: str
    synonyms: list[str]
    subType: str
    agentEnabled: bool
    beastmodeId: str


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_dataset_ai_readiness(
    auth: DomoAuth,
    dataset_id: str,
    dictionary_id: str | None = None,
    dictionary_name: str | None = None,
    columns: list[ColumnsDict] | None = None,
    description: str | None = None,
    body: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    body = body or {
        "id": dictionary_id,
        "name": dictionary_name,
        "description": description,
        "columns": columns,
    }

    body.update({"datasetId": dataset_id})

    url = f"https://{auth.domo_instance}.domo.com/api/ai/readiness/v1/data-dictionary/dataset/{dataset_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise AICRUDError(operation="update", res=res, entity_id=dataset_id)

    return res


def generate_image_to_text_body(
    image_data: str,
    media_type: str = "image/png",
    text_input: str | None = None,
    system_prompt: str | None = None,
    model: str = "domo.domo_ai.domogpt-chat-medium-v1.1:anthropic",
) -> dict:
    """Build the request body for the Image to Text AI service."""
    default_system = (
        "You are an AI assistant tasked with performing Optical Character Recognition "
        "(OCR) on an image. Your goal is to accurately identify and transcribe any text "
        "present in the image."
    )
    return {
        "input": text_input or "",
        "system": system_prompt or default_system,
        "promptTemplate": {"template": "${input}"},
        "model": model,
        "image": {
            "mediaType": media_type,
            "type": "base64",
            "data": image_data,
        },
    }


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def run_image_to_text(
    auth: DomoAuth,
    image_data: str,
    media_type: str = "image/png",
    text_input: str | None = None,
    system_prompt: str | None = None,
    model: str = "domo.domo_ai.domogpt-chat-medium-v1.1:anthropic",
    body: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Run the Domo AI Image to Text (OCR) model.

    Args:
        auth: Domo authentication credentials.
        image_data: Base64-encoded image content.
        media_type: MIME type of the image (e.g. ``"image/png"``).
        text_input: Optional additional instructions to pass as input.
        system_prompt: Override the default OCR system prompt.
        model: Domo AI model identifier.
        body: Override the entire request body (all other args ignored).
        return_raw: Return raw ``ResponseGetData`` without extracting text.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/image/text"

    request_body = body or generate_image_to_text_body(
        image_data=image_data,
        media_type=media_type,
        text_input=text_input,
        system_prompt=system_prompt,
        model=model,
    )

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=request_body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise AICRUDError(operation="image to text", res=res)

    res.response["output"] = res.response["choices"][0]["output"]

    return res


# ---------------------------------------------------------------------------
# ML Models  (datascience/ml/v1/models)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_ml_model(
    auth: DomoAuth,
    model_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = (
        f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/models/{model_id}"
    )
    res = await gd.get_data(auth=auth, url=url, method="DELETE", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(operation="delete ml model", res=res, entity_id=model_id)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_ml_model_by_id(
    auth: DomoAuth,
    model_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = (
        f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/models/{model_id}"
    )
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res, entity_id=model_id)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_ml_model_ownership(
    auth: DomoAuth,
    model_id: str,
    user_id: int,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/models/{model_id}/ownership"
    body = {"userId": user_id}
    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(
            operation="update ml model ownership", res=res, entity_id=model_id
        )
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_ml_models(
    auth: DomoAuth,
    body: dict | None = None,
    limit: int = 50,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/search/models"
    request_body = body or {
        "limit": limit,
        "sortFieldMap": {"CREATED": "DESC"},
        "searchFieldMap": {"NAME": ""},
        "filters": [],
        "metricFilters": {},
        "dateFilters": {},
        "sortMetricMap": {},
    }
    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=request_body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_ml_model(
    auth: DomoAuth,
    model_id: str,
    body: dict | None = None,
    name: str | None = None,
    description: str | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = (
        f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/models/{model_id}"
    )
    request_body = body or {"id": model_id, "name": name, "description": description}
    res = await gd.get_data(
        auth=auth, url=url, method="PUT", body=request_body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(operation="update ml model", res=res, entity_id=model_id)
    return res


# ---------------------------------------------------------------------------
# ML Projects  (datascience/ml/v1/projects)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_ml_project(
    auth: DomoAuth,
    project_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/projects/{project_id}"
    res = await gd.get_data(auth=auth, url=url, method="DELETE", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(operation="delete ml project", res=res, entity_id=project_id)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_ml_project_by_id(
    auth: DomoAuth,
    project_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/projects/{project_id}"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res, entity_id=project_id)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_ml_project_ownership(
    auth: DomoAuth,
    project_id: str,
    user_id: int,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/projects/{project_id}/ownership"
    body = {"userId": user_id}
    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(
            operation="update ml project ownership", res=res, entity_id=project_id
        )
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_ml_projects(
    auth: DomoAuth,
    body: dict | None = None,
    limit: int = 50,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/search/projects"
    request_body = body or {
        "limit": limit,
        "sortFieldMap": {"CREATED": "DESC"},
        "searchFieldMap": {"NAME": ""},
        "filters": [],
        "dateFilters": {},
    }
    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=request_body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_ml_project(
    auth: DomoAuth,
    project_id: str,
    body: dict | None = None,
    name: str | None = None,
    description: str | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/datascience/ml/v1/projects/{project_id}"
    request_body = body or {"id": project_id, "name": name, "description": description}
    res = await gd.get_data(
        auth=auth, url=url, method="PUT", body=request_body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(operation="update ml project", res=res, entity_id=project_id)
    return res


# ---------------------------------------------------------------------------
# AI Service Layer — Sessions & Settings
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_ai_session(
    auth: DomoAuth,
    session_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/sessions/{session_id}"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res, entity_id=session_id)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_ai_session_context(
    auth: DomoAuth,
    session_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = (
        f"https://{auth.domo_instance}.domo.com/api/ai/v1/sessions/{session_id}/context"
    )
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res, entity_id=session_id)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_ai_settings(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/settings/general"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res


# ---------------------------------------------------------------------------
# AI Service Layer — Assistant (Chat and App Catalyst)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_app_with_catalyst(
    auth: DomoAuth,
    text_input: str,
    session_id: str | None = None,
    datasource_ids: list[str] | None = None,
    card_ids: list[str] | None = None,
    page_ids: list[str] | None = None,
    body: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/assistant/toolkits/APP_GENERATION_AGENT/execute/streaming"
    request_body = body or {
        "input": text_input,
        "sessionId": session_id,
        "aiAssistantContext": {
            "dataSourceIds": datasource_ids or [],
            "cardIds": card_ids or [],
            "pageIds": page_ids or [],
            "filters": [],
            "ignorableDataSourceIds": [],
        },
        "agentType": "TOOL_CALLING",
    }
    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=request_body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(operation="create app with catalyst", res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def ask_chat(
    auth: DomoAuth,
    text_input: str,
    session_id: str | None = None,
    datasource_ids: list[str] | None = None,
    card_ids: list[str] | None = None,
    page_ids: list[str] | None = None,
    body: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/assistant/toolkits/DOMO_BASIC_ASSISTANT/execute/streaming"
    request_body = body or {
        "input": text_input,
        "sessionId": session_id,
        "aiAssistantContext": {
            "dataSourceIds": datasource_ids or [],
            "cardIds": card_ids or [],
            "pageIds": page_ids or [],
            "filters": [],
            "ignorableDataSourceIds": [],
        },
        "agentType": "REACT",
    }
    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=request_body, context=context
    )
    if return_raw:
        return res
    if not res.is_success:
        raise AICRUDError(operation="ask chat", res=res)
    return res


# ---------------------------------------------------------------------------
# AI Service Layer — Settings/Models (Forecasting & Image)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_forecasting_models(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/settings/services/forecasting/models"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_forecasting_default_model(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/settings/services/forecasting/models/default"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_image_models(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/settings/services/image/models"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_image_default_model(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/ai/v1/settings/services/image/models/default"
    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)
    if return_raw:
        return res
    if not res.is_success:
        raise AIGETError(res=res)
    return res
