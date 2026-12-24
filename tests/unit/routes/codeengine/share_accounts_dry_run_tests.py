"""`dry_run` on share_accounts_with_package must simulate the write, not perform it.

`dry_run` was previously declared and then discarded (`_ = dry_run`), so
`dry_run=True` performed the real, destructive write. Because it is an explicit
named parameter it never reached `RouteContext.dry_run`.

The subtlety: `dry_run` must NOT be applied to the reads. This route fetches the
package and version to build its request body, and a simulated read returns a
stub with no "code"/"version" keys — so a naive fix blows up before the caller
ever sees the body they asked to preview.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.codeengine import crud

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)

_PACKAGE = {"id": "pkg-1", "name": "p", "environment": "LAMBDA", "language": "PYTHON"}
_VERSION = {
    "code": "def hello(): pass",
    "version": "1.0.0",
    "functions": [],
    "configuration": {"accountsMapping": [{"accountId": 1, "alias": "existing"}]},
}
_MAPPINGS = [{"accountId": 71, "alias": "zz_test"}]


def _install(monkeypatch, calls):
    async def fake(**kwargs):
        calls.append(kwargs)
        context = kwargs.get("context")
        if context is not None and context.dry_run:
            return ResponseGetData(
                status=200,
                response={
                    "dry_run": True,
                    "method": kwargs.get("method"),
                    "url": kwargs.get("url"),
                    "body": kwargs.get("body"),
                },
                is_success=True,
                additional_information={"dry_run": True},
            )
        url = kwargs.get("url", "")
        if str(kwargs.get("method", "")).upper() == "GET":
            return ResponseGetData(
                status=200,
                response=_VERSION
                if "/versions/" in url or "1.0.0" in url
                else _PACKAGE,
                is_success=True,
            )
        return ResponseGetData(status=200, response={"ok": True}, is_success=True)

    monkeypatch.setattr(gd, "get_data", fake)
    monkeypatch.setattr(
        crud.codeengine_routes,
        "get_current_package_version",
        lambda **kw: _async("1.0.0"),
    )
    monkeypatch.setattr(
        crud.codeengine_routes,
        "get_codeengine_package_by_id",
        lambda **kw: _async(ResponseGetData(200, _PACKAGE, True)),
    )
    monkeypatch.setattr(
        crud.codeengine_routes,
        "get_codeengine_package_by_id_and_version",
        lambda **kw: _async(ResponseGetData(200, _VERSION, True)),
    )


async def _coro(value):
    return value


def _async(value):
    return _coro(value)


@pytest.mark.asyncio
async def test_dry_run_does_not_send_the_write(monkeypatch):
    calls: list = []
    _install(monkeypatch, calls)

    res = await crud.share_accounts_with_package(
        auth=token_auth,
        package_id="pkg-1",
        account_mappings=_MAPPINGS,
        version_id="1.0.0",
        dry_run=True,
    )

    posts = [c for c in calls if str(c.get("method", "")).upper() == "POST"]
    assert len(posts) == 1, "expected exactly one write attempt"
    assert posts[0]["context"].dry_run is True, "the write was sent for real"
    assert res.is_dry_run is True


@pytest.mark.asyncio
async def test_dry_run_result_is_distinguishable_from_a_real_one(monkeypatch):
    """The trap: a dry run returns status=200, is_success=True. Only
    `is_dry_run` separates it from a write that actually landed."""
    calls: list = []
    _install(monkeypatch, calls)

    res = await crud.share_accounts_with_package(
        auth=token_auth,
        package_id="pkg-1",
        account_mappings=_MAPPINGS,
        version_id="1.0.0",
        dry_run=True,
    )

    assert res.is_success is True
    assert res.status == 200
    assert res.is_dry_run is True


@pytest.mark.asyncio
async def test_dry_run_still_builds_the_real_body(monkeypatch):
    """The preview is worthless if the reads were simulated too."""
    calls: list = []
    _install(monkeypatch, calls)

    res = await crud.share_accounts_with_package(
        auth=token_auth,
        package_id="pkg-1",
        account_mappings=_MAPPINGS,
        version_id="1.0.0",
        dry_run=True,
    )

    body = res.response["body"]
    assert body["code"] == _VERSION["code"], "body was built from a simulated read"


@pytest.mark.asyncio
async def test_without_dry_run_the_write_is_real(monkeypatch):
    calls: list = []
    _install(monkeypatch, calls)

    res = await crud.share_accounts_with_package(
        auth=token_auth,
        package_id="pkg-1",
        account_mappings=_MAPPINGS,
        version_id="1.0.0",
    )

    posts = [c for c in calls if str(c.get("method", "")).upper() == "POST"]
    assert posts[0]["context"].dry_run is False
    assert res.is_dry_run is False


@pytest.mark.asyncio
async def test_dry_run_honoured_from_the_context_too(monkeypatch):
    """`dry_run` can arrive on RouteContext instead of as the named parameter."""
    from domolibrary.client.context import RouteContext

    calls: list = []
    _install(monkeypatch, calls)

    res = await crud.share_accounts_with_package(
        auth=token_auth,
        package_id="pkg-1",
        account_mappings=_MAPPINGS,
        version_id="1.0.0",
        context=RouteContext(dry_run=True),
    )

    assert res.is_dry_run is True
    assert res.response["body"]["code"] == _VERSION["code"]


def test_is_dry_run_defaults_to_false_on_an_ordinary_response():
    assert ResponseGetData(200, {}, True).is_dry_run is False
    assert ResponseGetData(200, {}, True, additional_information={}).is_dry_run is False
    assert (
        ResponseGetData(
            200, {}, True, additional_information={"dry_run": True}
        ).is_dry_run
        is True
    )
