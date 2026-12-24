"""Requests shared and paced within one trace."""

import asyncio

import httpx

from domolibrary.client.trace_scope import send_request, within_trace


def session_answering(*statuses: int):
    """A session that answers in turn, and the requests it was sent."""
    sent: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(statuses[min(len(sent), len(statuses)) - 1])

    return httpx.AsyncClient(transport=httpx.MockTransport(handle)), sent


def get(token: str = "a", method: str = "GET") -> dict:
    return {
        "method": method,
        "url": "https://pubco.domo.com/api/x",
        "params": None,
        "headers": {"x-domo-developer-token": token},
    }


@within_trace
async def together(session, *requests):
    return await asyncio.gather(*(send_request(session, x) for x in requests))


async def test_a_get_is_sent_once_for_callers_who_ask_together():
    session, sent = session_answering(200)

    await together(session, get(), get(), get())

    assert len(sent) == 1


async def test_nothing_is_kept_after_the_trace():
    session, sent = session_answering(200)

    await together(session, get())
    await together(session, get())
    await send_request(session, get())

    assert len(sent) == 3


async def test_another_credential_and_a_write_are_not_shared():
    session, sent = session_answering(200)

    await together(session, get("a"), get("b"), get(method="POST"), get(method="POST"))

    assert len(sent) == 4


async def test_a_failure_that_may_pass_is_asked_again():
    session, sent = session_answering(503, 200)

    first, second, third = await together(session, get(), get(), get())

    assert sorted([first.status_code, second.status_code, third.status_code]) == [
        200,
        200,
        503,
    ]
    assert len(sent) == 2


def search(*user_ids: str, path: str = "/api/identity/v1/users/search") -> dict:
    return {
        "method": "POST",
        "url": f"https://pubco.domo.com{path}",
        "params": None,
        "headers": {"x-domo-developer-token": "a"},
        "json": {"filters": list(user_ids)},
    }


async def test_a_user_search_is_sent_once_per_question():
    session, sent = session_answering(200)

    await together(session, search("1"), search("1"), search("2"))

    assert len(sent) == 2
