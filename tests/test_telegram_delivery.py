"""Outbound Telegram lifecycle. Every request ends in a local test double."""

import io
import json
import threading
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


def bot_info():
    return {"id": 123, "is_bot": True, "first_name": "Test"}


def sent(chat=17, message=44):
    return {"message_id": message, "date": 123, "chat": {"id": chat, "type": "private"}}


def success(result=None):
    return response({"ok": True, "result": sent() if result is None else result})


def reply(req, **_kwargs):
    if req.full_url.endswith("/getMe"):
        return success(bot_info())
    if req.full_url.endswith("/getUpdates"):
        return success([])
    return success(sent(int(json.loads(req.data)["chat_id"])))


def parse_error():
    return {"ok": False, "error_code": 400, "description": "Bad Request: can't parse entities: invalid offset"}


@pytest.fixture(autouse=True)
def transport():
    with patch("urllib.request.urlopen") as mock, patch("connectors.telegram_connector.time.sleep"):
        mock.side_effect = reply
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
    transport.side_effect = [response({"ok": False}), success(bot_info()), success()]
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
        return success(bot_info())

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
        transport.side_effect = reply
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


@pytest.mark.parametrize("data", [
    {"ok": "false", "result": bot_info()},
    {"ok": 1, "result": bot_info()},
    {"ok": True, "result": True}, {"ok": True, "result": "yes"},
    {"ok": True, "result": {"error": "failed"}},
    {"ok": True, "result": {"id": 1, "is_bot": False, "first_name": "Test"}},
    {"ok": True, "result": {**bot_info(), "id": True}},
    {"ok": True, "result": {**bot_info(), "id": -1}},
    {"ok": True, "result": {**bot_info(), "first_name": ""}},
    {"ok": True, "result": bot_info(), "error_code": 400},
])
def test_connection_requires_a_bot_receipt(transport, data):
    conn = bot()
    transport.side_effect = [response(data), success()]
    assert not conn.connect()
    assert conn.status is ConnectorStatus.ERROR
    assert not conn.send_message("", "draft")
    assert transport.call_count == 1


@pytest.mark.parametrize("data", [
    {"ok": "false", "result": sent()}, {"ok": True, "result": {"error": "failed"}},
    {"ok": True, "result": True}, {"ok": True, "result": sent(18)},
    {"ok": True, "result": sent(message=False)}, {"ok": True, "result": sent(message=-1)},
    {"ok": True, "result": {**sent(), "date": 0}},
    {"ok": True, "result": {**sent(), "chat": {}}},
    {"ok": True, "result": sent(), "error_code": 400},
])
def test_success_needs_a_matching_message(transport, data):
    conn = bot()
    assert conn.connect()
    transport.side_effect = [response(data), success()]
    assert not conn.send_message("", "draft")
    assert transport.call_count == 2


@pytest.mark.parametrize("http", [True, False])
@pytest.mark.parametrize("raw", [
    json.dumps({**parse_error(), "result": sent()}),
    json.dumps({**parse_error(), "result": None}),
    json.dumps({**parse_error(), "error_code": 400.0}),
    json.dumps({**parse_error(), "description": "Bad Request: can't parse entitiesX: text"}),
    json.dumps({**parse_error(), "description": "Bad Request: can't parse entities: "}),
    '{"ok": true, ' + json.dumps(parse_error())[1:],
    '{"error_code": 429, ' + json.dumps(parse_error())[1:],
])
def test_ambiguous_format_errors_do_not_trigger_fallback(transport, http, raw):
    conn = bot()
    assert conn.connect()
    bad = io.BytesIO(raw.encode())
    if http:
        bad = urllib.error.HTTPError("https://example.invalid", 400, "Bad Request", {}, bad)
    transport.side_effect = [bad, success()]
    assert not conn.send_message("", "draft")
    assert transport.call_count == 2


def test_message_zero_is_valid_and_channel_names_are_supported(transport):
    conn = bot()
    assert conn.connect()
    result = sent(-23, 0)
    result["chat"].update(type="channel", username="DemoChannel")
    transport.side_effect = [success(result)]
    assert conn.send_message("@demochannel", "draft")


def updates():
    return [{"update_id": i, "message": {"chat": {"id": 17}, "text": "test", "date": 1}} for i in [3, 4]]


@pytest.mark.parametrize("action", ["disconnect", "reconnect", "stop"])
def test_late_poll_does_not_dispatch_or_advance_offset(transport, action):
    conn = bot()
    assert conn.connect()
    entered, finish = threading.Event(), threading.Event()
    calls = []

    def delayed(req, **kwargs):
        if not req.full_url.endswith("/getUpdates"):
            return reply(req, **kwargs)
        entered.set()
        if not finish.wait(3):
            raise AssertionError("event never released")
        return success(updates())

    transport.side_effect = delayed
    thread, stop = conn.poll_threaded(calls.append, interval=0.005)
    try:
        assert entered.wait(2)
        if action == "stop":
            stop.set()
        else:
            assert conn.disconnect()
            if action == "reconnect":
                assert conn.connect()
        finish.set()
        thread.join(1)
        assert not thread.is_alive()
        assert calls == []
        assert conn._last_update_id == 0
    finally:
        finish.set()
        stop.set()
        thread.join(2)


def test_callback_disconnect_drops_rest_of_batch(transport):
    conn = bot()
    assert conn.connect()
    transport.side_effect = [success(updates())]
    calls = []

    def consume(msg):
        calls.append(msg)
        conn.disconnect()

    conn.poll_loop(consume, interval=0.001)
    assert len(calls) == 1


@pytest.mark.parametrize("second", [False, True])
@pytest.mark.parametrize("reconnect", [False, True])
def test_disconnect_during_request_construction(transport, second, reconnect):
    from urllib.request import Request

    conn = bot()
    assert conn.connect()
    ready, finish = threading.Event(), threading.Event()
    outcome = []
    calls = []

    def delayed(*args, **kwargs):
        request = Request(*args, **kwargs)
        if request.full_url.endswith("/sendMessage"):
            calls.append(request)
            if len(calls) == 1 + second:
                ready.set()
                if not finish.wait(3):
                    raise AssertionError("request was never released")
        return request

    def fake(req, **kw):
        if second and req.full_url.endswith("/sendMessage"):
            return response(parse_error())
        return reply(req, **kw)

    transport.side_effect = fake
    with patch("urllib.request.Request", side_effect=delayed):
        thread = threading.Thread(target=lambda: outcome.append(conn.send_message("", "draft")))
        thread.start()
        try:
            assert ready.wait(2)
            conn.disconnect()
            if reconnect:
                assert conn.connect()
        finally:
            finish.set()
            thread.join(3)
    assert not thread.is_alive()
    assert outcome == [False]
    assert transport.call_count == 1 + second + reconnect

def test_a_private_notice_needs_the_expected_bot_and_connected_owner(transport):
    client = bot()
    assert not client.send_private_notice(17, "Test", expected_bot_id=123)
    transport.assert_not_called()
    assert client.connect()
    assert client.send_private_notice(17, "Prüfung abgeschlossen.", expected_bot_id=123)
    assert transport.call_count == 2
    request = transport.call_args.args[0]
    assert request.full_url.endswith("/sendMessage")
    assert json.loads(request.data) == {"chat_id": "17", "text": "Prüfung abgeschlossen."}
    assert client.disconnect()
    assert not client.send_private_notice(17, "Test", expected_bot_id=123)
    assert transport.call_count == 2


@pytest.mark.parametrize("recipient", ["", None, False, 0, "0", "017", "+17", -17, "18", "17 ", "@someone", "\uff11\uff17"])
def test_a_notice_never_guesses_or_changes_the_private_chat(transport, recipient):
    client = bot()
    assert client.connect()
    assert not client.send_private_notice(recipient, "Test", expected_bot_id=123)
    transport.assert_called_once()


@pytest.mark.parametrize("owner", ["", None, True, 0, "017", "@name", -17, "18", "17 ", 2 ** 52])
def test_private_notices_require_one_configured_private_target(transport, owner):
    client = bot(owner=owner)
    assert client.connect()
    target = owner if owner == 2 ** 52 else "17"
    assert not client.send_private_notice(target, "Test", expected_bot_id=123)
    transport.assert_called_once()


@pytest.mark.parametrize("expected", [None, "123", 0, False, 123.0, -123, 456])
def test_a_notice_never_substitutes_a_different_bot(transport, expected):
    client = bot()
    assert client.connect()
    assert not client.send_private_notice("17", "Test", expected_bot_id=expected)
    transport.assert_called_once()


@pytest.mark.parametrize("text", [None, 42, "", "   ", "a" * 4097, "\ud800"])
def test_unusable_notice_is_rejected_locally(transport, text):
    client = bot()
    assert client.connect()
    assert not client.send_private_notice(17, text, expected_bot_id=123)
    transport.assert_called_once()


@pytest.mark.parametrize("bad", [
    TimeoutError(), response(parse_error()), success(sent(chat=20)), success({**sent(), "chat": {"id": 17}}),
    success({**sent(), "chat": {"id": 17, "type": "group"}}), success({**sent(), "chat": {"id": 17, "type": "channel"}}),
    success({**sent(), "from": {"id": 124, "is_bot": True}}),
    success({**sent(), "from": {"id": 123, "is_bot": False}}),
    success({**sent(), "from": {"id": 123.0, "is_bot": True}}),
    success({**sent(), "from": None}), success({**sent(), "date": 0}),
])
def test_a_notice_attempt_is_never_repeated_on_an_inconclusive_receipt(transport, bad):
    client = bot()
    assert client.connect()
    transport.side_effect = [bad]
    assert not client.send_private_notice("17", "Text", expected_bot_id=123)
    assert transport.call_count == 2


@pytest.mark.parametrize("bad", [
    ValueError("private-detail"), RuntimeError("private-detail"), urllib.error.URLError("private-detail"),
    response({"ok": False, "error_code": 403, "description": "private-detail"}),
])
def test_status_diagnostics_omit_remote_and_transport_text(transport, capsys, bad):
    client = bot()
    assert client.connect()
    transport.side_effect = [bad]
    assert not client.send_message("17", "Test")
    captured = capsys.readouterr()
    assert "private-detail" not in captured.err + captured.out

def test_a_matching_sender_receipt_confirms_the_bot(transport):
    client = bot()
    assert client.connect()
    transport.side_effect = [success({**sent(), "from": {"id": 123, "is_bot": True}})]
    assert client.send_private_notice("17", "Test", expected_bot_id=123)
    assert transport.call_count == 2


def test_a_late_notice_cannot_cross_connection_changes(transport, monkeypatch):
    client = bot()
    assert client.connect()
    call = client._api_call

    def before_transport(*args, **kwargs):
        client.disconnect()
        return call(*args, **kwargs)

    monkeypatch.setattr(client, "_api_call", before_transport)
    assert not client.send_private_notice("17", "Test", expected_bot_id=123)
    transport.assert_called_once()


@pytest.mark.parametrize("extra", [
    {"text": "Other message"}, {"text": None}, {"text": {}}, {"text": ""},
    {"text": "Test "}, {"text": "test"}, {"text": ["Test"]},
    {"sender_chat": {"id": -15, "type": "channel"}},
    {"via_bot": {"id": 124, "is_bot": True}}, {"sender_business_bot": {"id": 124, "is_bot": True}},
    {"business_connection_id": "other"}, {"photo": [{"file_id": "demo"}]},
    {"migrate_to_chat_id": -15}, {"new_chat_members": [bot_info()]},
    {"caption": "Test"}, {"forward_origin": {"type": "user"}}, {"is_from_offline": True},
    {"contact": {}}, {"poll": {}}, {"paid_media": {}}, {"video": {}}, {"rich_message": {}},
    {"guest_bot_caller_user": {"id": 124}}, {"effect_id": "other"},
    {"reply_to_message": sent(18)}, {"edit_date": 142}, {"reply_markup": {"inline_keyboard": []}},
    {"receiver_user": {"id": 18}}, {"is_topic_message": True}, {"message_thread_id": 41},
    {"chat": {"id": 17, "type": "private", "is_direct_messages": True}},
    {"chat": {"id": 17, "type": "private", "is_forum": True}},
    {"entities": "text"}, {"entities": [{}]}, {"entities": None},
    {"has_protected_content": "yes"}, {"unknown_payload": "example"},
])
def test_one_plain_notice_does_not_confirm_a_conflicting_receipt(transport, extra):
    client = bot()
    assert client.connect()
    receipt = {**sent(message=0), "from": bot_info(), "text": "Test", **extra}
    transport.side_effect = [success(receipt)]
    assert not client.send_private_notice(17, "Test", expected_bot_id=123)
    assert transport.call_count == 2


@pytest.mark.parametrize("extra", [
    {}, {"text": "Geprüft."}, {"from": bot_info()}, {"text": "Geprüft.", "from": bot_info()},
    {"text": "Geprüft.", "entities": [], "has_protected_content": True},
    {"chat": {"id": 17, "type": "private", "first_name": "Alex", "username": "demo"}},
])
def test_private_receipt_accepts_matching_or_absent_optional_fields(transport, extra):
    client = bot()
    assert client.connect()
    transport.side_effect = [success({**sent(message=0), **extra})]
    assert client.send_private_notice(17, "Geprüft.", expected_bot_id=123)
    assert transport.call_count == 2
