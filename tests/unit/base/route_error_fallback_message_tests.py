"""RouteError/AuthError must be constructible from any failed response (issue #1576)."""

import pytest

import domolibrary.base.exceptions as dmde
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish.exceptions import CRUD_Publish_Error, GET_Publish_Error

NO_DETAIL = "Response carried no error message"


def _failed(status: int, body) -> ResponseGetData:
    return ResponseGetData(status=status, response=body, is_success=False)


@pytest.mark.unit
@pytest.mark.parametrize("error_cls", [GET_Publish_Error, CRUD_Publish_Error])
def test_empty_body_500_builds_named_route_error(error_cls):
    error = error_cls(_failed(500, ""))

    assert isinstance(error, dmde.RouteError)
    assert error.status == 500
    assert error.message == NO_DETAIL
    assert str(error).count("HTTP 500") == 1


@pytest.mark.unit
def test_dict_body_without_message_fields_names_keys_only():
    error = GET_Publish_Error(
        _failed(502, {"detail": "bad", "access_token": "SECRET123"})
    )

    assert isinstance(error, dmde.RouteError)
    assert error.message == (
        "Response had no message, error or reason (fields: detail, access_token)"
    )
    assert "SECRET123" not in str(error)
    assert str(error).count("HTTP 502") == 1


@pytest.mark.unit
def test_empty_dict_body_builds_named_route_error():
    error = GET_Publish_Error(_failed(503, {}))

    assert error.message == NO_DETAIL


@pytest.mark.unit
def test_short_text_body_is_the_message():
    error = GET_Publish_Error(_failed(500, "  upstream exploded  "))

    assert error.message == "upstream exploded"


@pytest.mark.unit
def test_huge_text_body_is_bounded():
    error = GET_Publish_Error(_failed(500, "<html>" + "x" * 1_000_000))

    assert len(str(error)) < 1000


@pytest.mark.unit
def test_bytes_body_is_not_dumped():
    error = GET_Publish_Error(_failed(500, b"SECRET123"))

    assert "SECRET123" not in str(error)
    assert error.message == NO_DETAIL


@pytest.mark.unit
def test_explicit_body_message_still_wins():
    error = GET_Publish_Error(_failed(400, {"message": "bad input"}))

    assert error.message == "bad input"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({}, NO_DETAIL),
        ({"detail": "x"}, "Response had no message, error or reason (fields: detail)"),
        ("", NO_DETAIL),
    ],
)
def test_auth_error_from_response_without_message_does_not_raise(body, expected):
    error = dmde.AuthError(_failed(401, body))

    assert error.message == expected
    assert error.status == 401


@pytest.mark.unit
@pytest.mark.parametrize(
    "body",
    [
        {"message": {"token": "SECRET3"}},
        {"error": ["SECRET4"]},
        {"reason": {"nested": ["SECRET5"]}},
    ],
)
@pytest.mark.parametrize("error_cls", [GET_Publish_Error, dmde.AuthError])
def test_non_string_message_field_is_not_dumped(error_cls, body):
    error = error_cls(_failed(500, body))

    assert "SECRET" not in str(error)
    field = next(iter(body))
    assert error.message == (
        f"Response had no message, error or reason (fields: {field})"
    )


@pytest.mark.unit
def test_oversized_message_field_is_capped_at_500():
    error = GET_Publish_Error(_failed(500, {"message": "x" * 10_000}))

    assert error.message == "x" * 500
