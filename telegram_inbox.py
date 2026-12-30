"""One private Telegram consumer. The application owns the durable checkpoint."""

import threading
from dataclasses import dataclass, field
from typing import Optional

from .base import ConnectorStatus
from .telegram_connector import _bot_receipt, _message_receipt


def _positive_id(value) -> bool:
    return type(value) is int and 0 < value < 2**52


def _plain(text) -> bool:
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        return False
    try:
        text.encode("utf-8")
    except UnicodeError:
        return False
    return True


def _private(chat, owner) -> bool:
    return (
        isinstance(chat, dict) and chat.get("type") == "private"
        and _positive_id(chat.get("id")) and str(chat["id"]) == owner
        and chat.get("is_forum", False) is False and chat.get("is_direct_messages", False) is False
    )


@dataclass(frozen=True)
class PrivateUpdate:
    """Only direct owner text has a payload. Other updates can only be acknowledged."""

    update_id: int
    message_id: Optional[int] = None
    sent_at: Optional[int] = None
    text: Optional[str] = field(default=None, repr=False)


def _decode(update, owner, offset):
    number = update.get("update_id") if isinstance(update, dict) else None
    if not _positive_id(number) or number < offset:
        raise RuntimeError("invalid_private_update")
    message = update.get("message")
    allowed = {
        "message_id", "date", "from", "chat", "text", "entities", "link_preview_options",
        "has_protected_content", "reply_to_message", "quote",
    }
    if (update.keys() != {"update_id", "message"} or not isinstance(message, dict)
            or not message.keys() <= allowed or not _private(message.get("chat"), owner)):
        return PrivateUpdate(number)
    sender = message.get("from")
    if (not isinstance(sender, dict) or sender.get("is_bot") is not False
            or not _positive_id(sender.get("id")) or str(sender["id"]) != owner
            or not _positive_id(message.get("message_id")) or not _positive_id(message.get("date"))
            or not _plain(message.get("text"))):
        return PrivateUpdate(number)
    return PrivateUpdate(number, message["message_id"], message["date"], message["text"])


class PrivateInbox:
    """Keep one verified bot connection for the entire exchange.

    Use a dedicated bot. No other poller, webhook or legacy get_messages loop
    may consume the same queue. Persist the outcome before acknowledging.
    """

    def __init__(self, client, owner: str, expected_bot_id: int):
        with client._state_lock:
            if (not isinstance(owner, str) or owner != client._default_recipient
                    or not 1 <= len(owner) <= 16 or not owner.isascii() or not owner.isdigit()
                    or owner.startswith("0") or not _positive_id(int(owner))
                    or not _positive_id(expected_bot_id) or not _bot_receipt(client._bot_info)
                    or client._bot_info["id"] != expected_bot_id or client._status != ConnectorStatus.CONNECTED
                    or client._connection is None):
                raise ValueError("private_inbox_not_configured")
            self._connection = client._connection
        self._client = client
        self._owner = owner
        self._bot = expected_bot_id
        self._lock = threading.Lock()
        self._pending: Optional[PrivateUpdate] = None
        self._offset = 0

    @property
    def active(self) -> bool:
        return self._client._current(self._connection, None)

    def receive(self) -> Optional[PrivateUpdate]:
        """Long poll for one update. An empty poll returns None. Never implicitly acknowledge."""
        with self._lock:
            if self._pending is not None or not self.active:
                raise RuntimeError("private_inbox_unavailable")
            # Send each high offset only once. After a lost response, start with
            # the oldest unconfirmed update and let the caller check its receipt.
            offset, self._offset = self._offset, 0
            items = self._client._api_call(
                "getUpdates", {"offset": offset, "limit": 1, "timeout": 25},
                retries=1, timeout=35, connection=self._connection,
            )
            if not self.active or not isinstance(items, list) or len(items) > 1:
                raise RuntimeError("private_poll_failed")
            if items:
                self._pending = _decode(items[0], self._owner, offset)
            return self._pending

    def acknowledge(self, item: PrivateUpdate) -> None:
        """Allow the next poll to confirm this exact update at Telegram."""
        with self._lock:
            if not self.active:
                raise RuntimeError("private_inbox_unavailable")
            if self._pending is None or item is not self._pending:
                raise ValueError("not_pending")
            self._offset = item.update_id + 1
            self._pending = None

    def _may_answer(self, item) -> bool:
        return self._pending is not None and item is self._pending and item.text is not None and self.active

    def typing(self, item: PrivateUpdate) -> bool:
        """Best-effort feedback for the current text, never an acknowledgement."""
        with self._lock:
            if not self._may_answer(item):
                return False
            result = self._client._api_call(
                "sendChatAction", {"chat_id": self._owner, "action": "typing"},
                retries=1, timeout=5, connection=self._connection,
            )
            return result is True and self.active

    def reply(self, item: PrivateUpdate, text: str) -> bool:
        """Send one plain text part. On an uncertain receipt, stop without retry."""
        with self._lock:
            if not self._may_answer(item) or not _plain(text):
                return False
            result = self._client._api_call(
                "sendMessage", {"chat_id": self._owner, "text": text, "link_preview_options": {"is_disabled": True}},
                retries=1, connection=self._connection,
            )
            if not self.active or not _message_receipt(result, self._owner):
                return False
            return (
                result["message_id"] > 0 and result.get("text") == text
                and _private(result["chat"], self._owner) and _bot_receipt(result.get("from"))
                and result["from"]["id"] == self._bot
                and result.keys() <= {"chat", "from", "date", "message_id", "text", "entities",
                                      "link_preview_options", "has_protected_content"}
            )
