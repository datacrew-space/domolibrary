"""The publish error classes share one base pair and one message rule (#1577)."""

import pytest

import domolibrary.base.exceptions as dmde
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish.exceptions import (
    CRUD_Publish_Error,
    GET_Publish_Error,
    GET_PublishContent_Error,
    GET_PublishStatus_Error,
    GET_PublishSubscriptions_Error,
)

READ_SUBCLASSES = [
    GET_PublishContent_Error,
    GET_PublishStatus_Error,
    GET_PublishSubscriptions_Error,
]


def _failed(status: int, body) -> ResponseGetData:
    return ResponseGetData(status=status, response=body, is_success=False)


@pytest.mark.unit
@pytest.mark.parametrize("error_cls", READ_SUBCLASSES)
def test_read_errors_are_get_publish_errors(error_cls):
    error = error_cls(_failed(500, ""))

    assert isinstance(error, GET_Publish_Error)
    assert isinstance(error, dmde.RouteError)


@pytest.mark.unit
@pytest.mark.parametrize("error_cls", [GET_Publish_Error, CRUD_Publish_Error])
def test_base_pair_are_route_errors(error_cls):
    assert issubclass(error_cls, dmde.RouteError)


@pytest.mark.unit
def test_base_pair_stays_distinct():
    assert not issubclass(GET_Publish_Error, CRUD_Publish_Error)
    assert not issubclass(CRUD_Publish_Error, GET_Publish_Error)


@pytest.mark.unit
@pytest.mark.parametrize("error_cls", READ_SUBCLASSES)
def test_domo_message_comes_through_and_status_prints_once(error_cls):
    error = error_cls(_failed(404, {"message": "publication not found"}))

    assert error.message == "publication not found"
    assert str(error).count("HTTP 404") == 1
