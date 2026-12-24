"""Lineage loads datasets without their connector account: it needs none, and
an account the caller cannot read is logged as a failure on every load."""

from types import SimpleNamespace

import pytest

from domolibrary.base.entities import DomoEntity
from domolibrary.classes.DomoDataset.dataset_default import DomoDataset_Default
from domolibrary.classes.DomoDataset.stream import DomoStream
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


@pytest.mark.parametrize(("is_get_account", "reads"), [(False, 0), (True, 1)])
async def test_stream_refresh_reads_the_account_only_as_asked(
    monkeypatch, is_get_account, reads
):
    calls = []

    async def get_account(self, **kwargs):
        calls.append(kwargs)

    async def get_by_id(cls, auth, stream_id, is_get_account=True, **kwargs):
        if is_get_account:
            calls.append(stream_id)

    monkeypatch.setattr(DomoStream, "get_account", get_account)
    monkeypatch.setattr(DomoStream, "get_by_id", classmethod(get_by_id))
    stream = object.__new__(DomoStream)
    stream.id = "stream"
    stream.auth = SimpleNamespace(domo_instance="pubco")

    await stream.refresh(is_get_account=is_get_account)

    assert len(calls) == reads
