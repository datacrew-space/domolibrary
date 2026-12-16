"""Lineage loads datasets without their connector account: it needs none, and
an account the caller cannot read is logged as a failure on every load."""

from types import SimpleNamespace

from domolibrary.base.entities import DomoEntity
from domolibrary.classes.DomoDataset.dataset_default import DomoDataset_Default
from domolibrary.classes.DomoEverywhere.core import DomoPublication
from domolibrary.classes.subentity.lineage.links import DomoLineageLink_Dataset
from domolibrary.classes.subentity.lineage.publish_models import PublisherMatch


async def test_dataset_link_does_not_load_the_account(monkeypatch):
    seen = {}

    async def get_by_id(**kwargs):
        seen.update(kwargs)

    monkeypatch.setitem(
        DomoEntity._entity_dispatch_registry,
        "DATA_SOURCE",
        SimpleNamespace(get_by_id=get_by_id),
    )
    await DomoLineageLink_Dataset.get_entity(SimpleNamespace(id="ds", auth=None))

    assert seen["is_get_account"] is False


async def test_publisher_dataset_is_loaded_without_the_account(monkeypatch):
    seen = {}

    async def get_by_id(cls, dataset_id, auth, **kwargs):
        seen.update(kwargs)

    monkeypatch.setattr(DomoDataset_Default, "get_by_id", classmethod(get_by_id))
    await DomoPublication.get_publisher_entity_for_subscriber(
        SimpleNamespace(auth=None),
        object.__new__(DomoDataset_Default),
        "sub",
        match=PublisherMatch("pub-ds", "name", ("pub-ds",)),
    )

    assert seen["is_get_account"] is False
