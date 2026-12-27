"""Outbound Telegram lifecycle. Every request ends in a local test double."""

import io
import json
import urllib.error
from unittest.mock import patch

import pytest

from connectors.base import ConnectorConfig, ConnectorStatus
from connectors.telegram_connector import TelegramConnector


def bot(token="test", owner="17"):
    return TelegramConnector(ConnectorConfig(
        name="demo",
        connector_type="telegram",
        auth_config={"bot_token": token},
        options={"owner_chat_id": owner},
    ))


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


def success():
    return response({"ok": True, "result": {"id": 123}})


def parse_error():
    return {"ok": False, "error_code": 400, "description": "Bad Request: can't parse entities: invalid offset"}


@pytest.fixture(autouse=True)
def transport():
    with patch("urllib.request.urlopen") as mock, patch("connectors.telegram_connector.time.sleep"):
        mock.side_effect = lambda *_a, **_kw: success()
        yield mock


@pytest.mark.parametrize("token", ["", " ", None, "test"])
def test_sending_needs_a_verified_connection(transport, token):
    conn = bot(token)
    if token != "test":
        assert not conn.connect()
    assert not conn.send_message("17", "draft")
    transport.assert_not_called()


def test_failed_connection_stops_sending_until_reconnected(transport):
    conn = bot()
    transport.side_effect = [response({"ok": False}), success(), success()]
    assert not conn.connect()
    assert not conn.send_message("17", "draft")
    assert transport.call_count == 1
    assert conn.connect()
    assert conn.send_message("17", "draft")


def test_disconnect_stops_sending_until_reconnected(transport):
    conn = bot()
    assert conn.connect()
    assert conn.disconnect()
    assert not conn.send_message("", "draft")
    assert transport.call_count == 1
    assert conn.connect()
    assert conn.send_message("", "draft")
    assert json.loads(transport.call_args.args[0].data)["chat_id"] == "17"


@pytest.mark.parametrize("owner, recipient", [("", ""), (None, ""), ("  ", ""), ("17", "   ")])
def test_unusable_recipient_never_reaches_transport(transport, owner, recipient):
    conn = bot(owner=owner)
    assert conn.connect()
    assert not conn.send_message(recipient, "draft")
    assert transport.call_count == 1


def test_explicit_recipient_remains_supported(transport):
    conn = bot()
    assert conn.connect()
    assert conn.send_message("23", "draft")
    assert json.loads(transport.call_args.args[0].data)["chat_id"] == "23"


@pytest.mark.parametrize("error", [
    TimeoutError(), urllib.error.URLError("interrupted"),
    urllib.error.HTTPError("https://example.invalid", 503, "not available", {}, io.BytesIO()),
    urllib.error.HTTPError("https://example.invalid", 400, "rejected", {}, io.BytesIO(b"not-json")),
    None, {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"},
    {"ok": False, "error_code": 429, "description": "Too many requests"},
])
def test_no_resend_on_uncertain_or_unrelated_failure(transport, error):
    conn = bot()
    assert conn.connect()
    transport.side_effect = [error if isinstance(error, Exception) else response(error), success()]
    assert not conn.send_message("17", "draft")
    assert transport.call_count == 2


@pytest.mark.parametrize("http", [True, False])
def test_plain_text_fallback_only_for_rejected_markup(transport, http):
    conn = bot()
    assert conn.connect()
    failure = response(parse_error())
    if http:
        failure = urllib.error.HTTPError("https://example.invalid", 400, "Bad Request", {}, failure)
    transport.side_effect = [failure, success()]
    assert conn.send_message("", "invalid *")
    first, second = [json.loads(c.args[0].data) for c in transport.call_args_list[1:]]
    assert first.pop("parse_mode") == "Markdown"
    assert first == second == {"chat_id": "17", "text": "invalid *"}


def test_late_get_me_cannot_reconnect_after_disconnect(transport):
    conn = bot()

    def late(*_args, **_kwargs):
        conn.disconnect()
        return success()

    transport.side_effect = late
    assert not conn.connect()
    assert conn.status is ConnectorStatus.DISCONNECTED
    assert not conn.send_message("17", "draft")
    assert transport.call_count == 1


@pytest.mark.parametrize("reconnect", [True, False])
def test_no_plain_fallback_across_disconnect(transport, reconnect):
    conn = bot()
    assert conn.connect()

    def late(*_args, **_kwargs):
        conn.disconnect()
        transport.side_effect = lambda *_a, **_kw: success()
        if reconnect:
            assert conn.connect()
        return response(parse_error())

    transport.side_effect = late
    assert not conn.send_message("17", "draft")
    assert transport.call_count == (3 if reconnect else 2)


@pytest.mark.parametrize("owner,expected", [
    ("", ["17", "23"]), ("17", ["17"]), (17, ["17"]), ("  ", []), (None, []), (" 17 ", []),
])
def test_sending_checks_do_not_change_inbound_filter(transport, owner, expected):
    conn = bot(owner=owner)
    assert conn.connect()
    updates = [
        {"update_id": i, "message": {"chat": {"id": chat}, "text": "test", "date": 1}}
        for i, chat in enumerate((17, 23), 1)
    ]
    transport.side_effect = [response({"ok": True, "result": updates})]
    assert [m.sender for m in conn.get_messages()] == expected


@pytest.mark.parametrize("owner,recipient", [(False, ""), (True, ""), (0, ""), ({}, ""), ("17", True), ("17", ["23"])])
def test_invalid_target_does_not_replace_or_fall_back_to_owner(transport, owner, recipient):
    conn = bot(owner=owner)
    assert conn.connect()
    assert not conn.send_message(recipient, "draft")
    assert transport.call_count == 1


def test_repeated_parse_failure_sends_plain_text_at_most_once(transport):
    conn = bot()
    assert conn.connect()
    transport.side_effect = [response(parse_error()), response(parse_error()), success()]
    assert not conn.send_message("", "draft")
    assert transport.call_count == 3


def test_a_timeout_on_plain_text_is_not_retried(transport):
    conn = bot()
    assert conn.connect()
    transport.side_effect = [response(parse_error()), TimeoutError(), success()]
    assert not conn.send_message("", "draft")
    assert transport.call_count == 3
