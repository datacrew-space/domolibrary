"""upload_data must work when the caller passes no logger."""

from types import SimpleNamespace

from domolibrary.utils.upload_data import upload_data


async def test_upload_data_without_logger_uses_default_logger():
    async def data_fn(auth, session, debug_api=False):
        return None  # nothing to upload

    auth = SimpleNamespace(domo_instance="inst")
    ds = SimpleNamespace(id="ds1", auth=auth)

    result = await upload_data(data_fn=data_fn, instance_auth=auth, consol_ds=ds)

    assert result is None
