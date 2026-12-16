"""Lineage registrations hold in a fresh interpreter.

Each case imports only the entity module a caller would import (or only the
lineage base) and asserts the lineage class or link class resolves, so a lookup
never depends on some other module having been imported first.
"""

import subprocess
import sys

import pytest

PARENT_CLASS_TO_MODULE = {
    "DomoDataset": "domolibrary.classes.DomoDataset.core",
    "DomoDataset_Default": "domolibrary.classes.DomoDataset.dataset_default",
    "DomoDatasetView": "domolibrary.classes.DomoDataset.view",
    "DomoSemanticModel": "domolibrary.classes.DomoDataset.semantic_model",
    "DomoDataflow": "domolibrary.classes.DomoDataflow.core",
    "MagicETL_Dataflow": "domolibrary.classes.DomoDataflow.core",
    "DomoCard": "domolibrary.classes.DomoCard.core",
    "DomoCard_Default": "domolibrary.classes.DomoCard.card_default",
    "DomoPage": "domolibrary.classes.DomoPage.core",
    "DomoPage_Default": "domolibrary.classes.DomoPage.core",
    "DomoPublication": "domolibrary.classes.DomoEverywhere.core",
    "DomoSubscription": "domolibrary.classes.DomoEverywhere.core",
    "DomoAppStudio": "domolibrary.classes.DomoAppStudio.core",
    "DomoRepository": "domolibrary.classes.DomoSandbox.core",
}

LINK_TYPES = [
    "DATA_SOURCE",
    "DATAFLOW",
    "CARD",
    "PAGE",
    "PUBLICATION",
    "SUBSCRIPTION",
]


def _run(code: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("parent_class", sorted(PARENT_CLASS_TO_MODULE))
def test_lineage_class_resolves_after_importing_the_entity(parent_class):
    module = PARENT_CLASS_TO_MODULE[parent_class]
    result = _run(
        f"import {module}\n"
        "from domolibrary.classes.subentity.lineage.base import DomoLineage\n"
        f"stub = type({parent_class!r}, (), {{'auth': None}})()\n"
        "lineage = DomoLineage.from_parent(stub)\n"
        "assert lineage is not None\n"
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("link_type", LINK_TYPES)
def test_lineage_link_class_resolves_from_the_link_module_alone(link_type):
    result = _run(
        "from domolibrary.classes.subentity.lineage.lineage_link import "
        "_get_lineage_link_class\n"
        f"assert _get_lineage_link_class({link_type!r}) is not None\n"
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("entity_type", ["PUBLICATION", "SUBSCRIPTION"])
def test_everywhere_link_type_loads_the_entity_it_dispatches_to(entity_type):
    result = _run(
        "from domolibrary.classes.subentity.lineage.lineage_link import "
        "_get_lineage_link_class\n"
        "from domolibrary.base.entities import DomoEntity\n"
        f"_get_lineage_link_class({entity_type!r})\n"
        f"assert {entity_type!r} in DomoEntity._entity_dispatch_registry\n"
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "module",
    [
        "domolibrary.classes.DomoAccount.core",
        "domolibrary.classes.DomoAccount.account_default",
    ],
)
def test_account_registered_by_importing_either_account_module(module):
    result = _run(
        f"import {module}\n"
        "from domolibrary.base.entities import DomoEntity\n"
        "assert 'ACCOUNT' in DomoEntity._entity_dispatch_registry\n"
    )
    assert result.returncode == 0, result.stderr


# (consumer module, module holding the registry, registry name, package of registrants)
REGISTRY_CONSUMERS = [
    (
        "domolibrary.classes.DomoAccount.config",
        "domolibrary.classes.DomoAccount.account_configs._registry",
        "_ACCOUNT_CONFIG_REGISTRY",
        "domolibrary.classes.DomoAccount.account_configs",
    ),
    (
        "domolibrary.classes.DomoDataset.stream",
        "domolibrary.classes.DomoDataset.stream_configs._base",
        "_CONFIG_REGISTRY",
        "domolibrary.classes.DomoDataset.stream_configs",
    ),
    (
        "domolibrary.classes.DomoDataflow.definition",
        "domolibrary.classes.DomoDataflow.action.base",
        "_ACTION_TYPE_REGISTRY",
        "domolibrary.classes.DomoDataflow.action",
    ),
    (
        "domolibrary.classes.DomoWorkflow.design",
        "domolibrary.classes.DomoWorkflow.tile.base",
        "_TILE_TYPE_REGISTRY",
        "domolibrary.classes.DomoWorkflow.tile",
    ),
]


@pytest.mark.parametrize(
    ("consumer", "registry_module", "registry_name", "package"),
    REGISTRY_CONSUMERS,
    ids=[row[2] for row in REGISTRY_CONSUMERS],
)
def test_registry_is_complete_after_importing_only_its_consumer(
    consumer, registry_module, registry_name, package
):
    """Importing the consumer fills the registry; importing every registrant adds nothing."""
    result = _run(
        f"import {consumer}\n"
        f"import {registry_module} as reg\n"
        f"before = dict(reg.{registry_name})\n"
        "assert before, 'registry is empty'\n"
        "import importlib, pkgutil\n"
        f"pkg = importlib.import_module({package!r})\n"
        "for info in pkgutil.walk_packages(pkg.__path__, pkg.__name__ + '.'):\n"
        "    importlib.import_module(info.name)\n"
        f"after = dict(reg.{registry_name})\n"
        "missing = sorted(set(after) - set(before))\n"
        "assert not missing, missing\n"
    )
    assert result.returncode == 0, result.stderr


def test_service_task_dispatches_nebula_function_to_the_code_engine_tile():
    result = _run(
        "import domolibrary.classes.DomoWorkflow.design\n"
        "from domolibrary.classes.DomoWorkflow.tile.service_task import "
        "DomoWorkflow_Tile_ServiceTask as S\n"
        "tile = S.from_dict({'id': 'a', 'type': 'serviceTaskNode', "
        "'data': {'taskType': 'nebulaFunction'}})\n"
        "assert type(tile).__name__ == 'DomoWorkflow_Tile_CodeEngine', type(tile)\n"
    )
    assert result.returncode == 0, result.stderr


def test_dataflow_from_dict_returns_magic_etl_for_a_magic_definition():
    result = _run(
        "from domolibrary.classes.DomoDataflow.core import DomoDataflow\n"
        "flow = DomoDataflow.from_dict(auth=None, obj={'id': '1', 'databaseType': 'MAGIC'})\n"
        "assert type(flow).__name__ == 'MagicETL_Dataflow', type(flow)\n"
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "module",
    [
        "domolibrary.classes.DomoDataset.dataset_default",
        "domolibrary.classes.DomoDataset.view",
        "domolibrary.classes.DomoCard.core",
        "domolibrary.classes.subentity.lineage.links",
    ],
)
def test_data_source_dispatches_to_the_factory_dataset(module):
    result = _run(
        f"import {module}\n"
        "from domolibrary.base.entities import DomoEntity\n"
        "cls = DomoEntity._entity_dispatch_registry['DATA_SOURCE']\n"
        "assert cls.__name__ == 'DomoDataset', cls\n"
    )
    assert result.returncode == 0, result.stderr
