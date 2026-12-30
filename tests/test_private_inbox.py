"""A single Telegram consumer with caller-controlled delivery checkpoints."""

import io
import json
from unittest.mock import patch

import pytest

from connectors.base import ConnectorConfig
from connectors.telegram_connector import TelegramConnector


def answer(data):
    return io.BytesIO(json.dumps({"ok": True, "result": data}).encode())


def identity():
    return {"id": 123, "is_bot": True, "first_name": "Example"}


def message(update_id=36, **changes):
    return {
        "update_id": update_id,
        "message": {
            "message_id": 41, "date": 1770000000, "text": "Büro 123",
            "chat": {"type": "private", "id": 17},
            "from": {"id": 17, "is_bot": False},
            **changes,
        },
    }


def sent(**changes):
    return answer({
        "message_id": 55, "date": 1770000001, "text": "Text * URL",
        "chat": {"type": "private", "id": 17}, "from": identity(),
        "entities": [{"type": "url", "offset": 7, "length": 3}],
        **changes,
    })


@pytest.fixture
def wire():
    with patch("urllib.request.urlopen") as mock:
        mock.return_value = answer(identity())
        yield mock


@pytest.fixture
def client(wire):
    client = TelegramConnector(ConnectorConfig(
        name="demo", connector_type="telegram",
        auth_config={"bot_token": "fixture"}, options={"owner_chat_id": "17"},
    ))
    assert client.connect()
    return client


def open_inbox(client):
    return client.private_inbox(owner="17", expected_bot_id=123)


def request(wire):
    req = wire.call_args.args[0]
    return req.full_url.split("/")[-1], json.loads(req.data)


@pytest.mark.parametrize(("owner", "bot"), [
    ("17", 321), ("17", True), ("17", 123.0), ("17", "123"), ("18", 123),
    (" 17", 123), ("@owner", 123), ("", 123), (False, 123), ("-17", 123),
])
def test_open_requires_both_pins(client, wire, owner, bot):
    with pytest.raises(ValueError):
        client.private_inbox(owner=owner, expected_bot_id=bot)
    assert wire.call_count == 1


def test_disconnected_has_no_inbox(client):
    client.disconnect()
    with pytest.raises(ValueError):
        open_inbox(client)


def test_one_update_requires_exact_acknowledgement(client, wire):
    box = open_inbox(client)
    wire.side_effect = [answer([message()]), answer([]), answer([])]
    item = box.receive()
    assert request(wire) == ("getUpdates", {"offset": 0, "limit": 1, "timeout": 25})
    assert (item.update_id, item.sent_at, item.message_id, item.text) == (36, 1770000000, 41, "Büro 123")
    assert "Büro" not in repr(item) and "fixture" not in repr(box)
    with pytest.raises(RuntimeError):
        box.receive()
    from dataclasses import replace
    twin = replace(item)
    with pytest.raises(ValueError):
        box.acknowledge(twin)
    assert not box.reply(twin, "No")
    assert wire.call_count == 2
    box.acknowledge(item)
    assert not box.typing(item)
    assert not box.reply(item, "No")
    with pytest.raises(ValueError):
        box.acknowledge(item)
    assert box.receive() is None
    assert request(wire)[1]["offset"] == 37
    # After an empty poll, never hold a high offset across a long idle period.
    assert box.receive() is None
    assert request(wire)[1]["offset"] == 0
    assert client._last_update_id == 0


@pytest.mark.parametrize("changes", [
    {"chat": {"id": 18, "type": "private"}}, {"chat": {"id": 17, "type": "group"}},
    {"chat": {"id": 17, "type": "private", "is_direct_messages": True}},
    {"chat": {"id": 17, "type": "private", "is_forum": True}},
    {"from": {"id": 18, "is_bot": False}}, {"from": {"id": 17, "is_bot": True}},
    {"from": {"id": "17", "is_bot": False}}, {"from": {"id": 17}},
    {"from": None}, {"sender_chat": {}}, {"via_bot": {}}, {"forward_origin": {}},
    {"business_connection_id": "other"}, {"edit_date": 17}, {"message_thread_id": 13},
    {"message_id": True}, {"date": -1}, {"date": None}, {"text": "   "},
    {"text": 4}, {"text": "x" * 4097}, {"text": "\ud800"}, {"photo": [{}]},
])
def test_unsupported_messages_can_only_be_skipped(client, wire, changes):
    box = open_inbox(client)
    wire.side_effect = [answer([message(**changes)]), answer([message(39)])]
    item = box.receive()
    assert (item.update_id, item.text, item.sent_at, item.message_id) == (36, None, None, None)
    assert not box.typing(item)
    assert not box.reply(item, "No")
    box.acknowledge(item)
    assert box.receive().text == "Büro 123"
    assert request(wire)[1]["offset"] == 37


@pytest.mark.parametrize("data", [
    {"update_id": 91, "edited_message": {}}, {**message(91), "callback_query": {}},
])
def test_other_update_kinds_never_expose_text(client, wire, data):
    box = open_inbox(client)
    wire.return_value = answer([data])
    item = box.receive()
    assert item.update_id == 91 and item.text is None


@pytest.mark.parametrize("data", [
    {}, [{}], [None], [message(0)], [message(True)], [message(-2)], [message("36")],
    [message(), message(37)], [message(2**64)],
])
def test_invalid_or_multiple_receipts_cannot_advance(client, wire, data):
    box = open_inbox(client)
    wire.side_effect = [answer(data), answer([message()])]
    with pytest.raises(RuntimeError):
        box.receive()
    assert box.receive().update_id == 36
    assert request(wire)[1]["offset"] == 0


def test_no_delivery_from_a_stale_response(client, wire):
    box = open_inbox(client)
    wire.side_effect = [answer([message()]), answer([message()])]
    box.acknowledge(box.receive())
    with pytest.raises(RuntimeError):
        box.receive()


def test_only_the_expected_private_chat_can_receive_plain_text(client, wire):
    box = open_inbox(client)
    wire.side_effect = [answer([message()]), answer(True), sent()]
    item = box.receive()
    assert box.typing(item)
    assert request(wire) == ("sendChatAction", {"chat_id": "17", "action": "typing"})
    assert box.reply(item, "Text * URL")
    assert request(wire) == ("sendMessage", {
        "chat_id": "17", "text": "Text * URL", "link_preview_options": {"is_disabled": True},
    })
    assert wire.call_count == 4


@pytest.mark.parametrize("changes", [
    {"message_id": 0}, {"chat": {"type": "group", "id": 17}},
    {"chat": {"type": "private", "id": 18}}, {"text": "wrong"},
    {"from": {**identity(), "id": 124}}, {"from": None}, {"business_connection_id": "other"},
])
def test_inconclusive_send_does_not_repeat(client, wire, changes):
    box = open_inbox(client)
    wire.side_effect = [answer([message()]), sent(**changes)]
    assert not box.reply(box.receive(), "Text * URL")
    assert wire.call_count == 3


def test_uncertain_reply_and_invalid_input(client, wire):
    box = open_inbox(client)
    wire.side_effect = [answer([message()]), OSError("no receipt")]
    item = box.receive()
    for text in ("", " ", "x" * 4097, "\udfff", None):
        assert not box.reply(item, text)
    assert not box.reply(item, "message")
    assert wire.call_count == 3


def test_a_reconnection_invalidates_every_old_handle(client, wire):
    box = open_inbox(client)
    wire.side_effect = [answer([message()]), answer(identity())]
    item = box.receive()
    assert client.connect()
    assert not box.active and not box.typing(item) and not box.reply(item, "No")
    with pytest.raises(RuntimeError):
        box.acknowledge(item)
    assert wire.call_count == 3


def test_disconnect_during_poll_returns_no_data(client, wire):
    box = open_inbox(client)

    def close(*args, **kwargs):
        client.disconnect()
        return answer([message()])

    wire.side_effect = close
    with pytest.raises(RuntimeError):
        box.receive()
    assert not box.active
