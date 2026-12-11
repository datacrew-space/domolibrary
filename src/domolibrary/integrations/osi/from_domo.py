"""Convert live Domo entities to OSI semantic models."""

from __future__ import annotations

__all__ = ["from_domo_semantic_model"]

from ...classes.DomoBeastMode.manager import DomoBeastModes
from ...classes.DomoBeastMode.template_definition import BeastModeTemplate
from ...classes.DomoDataset.data_model_definition import DataModelTemplate
from .data_model_converter import DataModelConverter
from .models import OsiSemanticModel


async def from_domo_semantic_model(sm) -> list[OsiSemanticModel]:
    """Fetch a data model's definition and convert it to OSI output.

    Calls ``sm.Model.get()`` to hydrate the definition, then runs
    ``DataModelConverter`` with an empty datasets dict (Phase 1.0 — no AI
    Readiness hydration).  Pass enriched ``datasets`` directly to
    ``DataModelConverter().convert()`` if you need AI Readiness metadata.

    Phase 1.5: also fetches each source dataset's aggregated Beast Modes and
    resolves any ``DOMO_BEAST_MODE()`` refs they contain, so the returned
    models include Beast-Mode-derived ``OsiMetric`` entries with
    self-contained expressions.

    Args:
        sm: DomoSemanticModel with auth embedded.

    Returns:
        list[OsiSemanticModel], one per source table in the data model.

    Raises:
        ValueError: if the API returns no model definition.
    """
    await sm.Model.get()
    if not sm.Model.template:
        raise ValueError(f"No model definition returned for data model {sm.id!r}")

    beastmodes = await _fetch_aggregated_beastmodes(sm.auth, sm.Model.template)

    return DataModelConverter().convert(
        sm.Model.template,
        {},
        beastmodes=beastmodes,
        domo_instance=sm.auth.domo_instance,
    )


async def _fetch_aggregated_beastmodes(
    auth, template: DataModelTemplate
) -> dict[str, list[BeastModeTemplate]]:
    """Fetch + resolve aggregated Beast Mode templates for a data model's datasets.

    For each source dataset in the model, fetches its linked Beast Modes,
    keeps only the aggregated ones, and resolves any ``DOMO_BEAST_MODE()``
    references they contain so ``DataModelConverter`` can build
    self-contained metric expressions.

    Args:
        auth: DomoAuth used for the Beast Mode API calls.
        template: The data model's hydrated definition.

    Returns:
        dict mapping datasource_id -> list[BeastModeTemplate] (aggregated only).
    """
    result: dict[str, list[BeastModeTemplate]] = {}

    for dataset_id in template.source_dataset_ids:
        bms = await DomoBeastModes(auth=auth).get_by_dataset(dataset_id=dataset_id)
        aggregated: list[BeastModeTemplate] = []
        for bm in bms:
            bm_template = await bm.Template.get(include_hidden=True)
            if not bm_template or not bm_template.aggregated:
                continue
            if bm_template.domo_beast_mode_refs:
                await bm_template.resolve_domo_beast_mode_refs(auth)
            aggregated.append(bm_template)

        if aggregated:
            result[dataset_id] = aggregated

    return result
