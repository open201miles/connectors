#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TelegramConnector — Telegram Bot API Connector
===============================================

Implementiert BaseConnector für die Telegram Bot API.
Benötigt: Bot-Token von @BotFather (Umgebungsvariable TG_BOT_TOKEN empfohlen).

Nur stdlib (urllib, json, threading) — keine externen Abhängigkeiten.

Schnellstart:

    import os
    from connectors.base import ConnectorConfig
    from connectors.telegram_connector import TelegramConnector

    config = ConnectorConfig(
        name="my_bot",
        connector_type="telegram",
        auth_type="api_key",
        auth_config={"bot_token": os.environ["TG_BOT_TOKEN"]},
        options={"owner_chat_id": ""},   # Optional: Nur diesen Chat akzeptieren
    )
    bot = TelegramConnector(config)
    if bot.connect():
        bot.send_message("CHAT_ID", "Hallo!")
        # Polling:
        thread, stop = bot.poll_threaded(on_message=lambda m: print(m.content))

BACH-Integration (optional):
    Wenn _secret_refs verwendet wird, SecretAdapter aus base.py übergeben:

        config = ConnectorConfig(
            name="my_bot",
            connector_type="telegram",
            auth_config={"_secret_refs": {"bot_token": "telegram_bot_token"}},
        )
        bot = TelegramConnector(config, secret_adapter=BachSecretAdapter())

MIT License — siehe LICENSE
"""

import json
import os
import socket
import sys
import time
import threading
import urllib.request
import urllib.error
from datetime import datetime
from typing import List, Optional, Callable, Tuple

# UTF-8 Encoding sicherstellen (wichtig auf Windows)
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
try:
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.stderr:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from connectors.base import (
    BaseConnector, ConnectorConfig, ConnectorStatus, Message, SecretAdapter
)


_MARKUP_REJECTED = object()


def _target_chat(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return ""
    target = str(value)
    return target if target == target.strip() and target != "0" else ""


def _unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate response field")
        obj[key] = value
    return obj


def _markup_rejected(method, params, body) -> bool:
    if method != "sendMessage" or not params or params.get("parse_mode") != "Markdown":
        return False
    if not isinstance(body, dict) or set(body) != {"ok", "error_code", "description"}:
        return False
    text = body["description"]
    prefix = "bad request: can't parse entities:"
    return (
        body["ok"] is False and type(body["error_code"]) is int and body["error_code"] == 400
        and isinstance(text, str) and text.casefold().startswith(prefix) and bool(text[len(prefix):].strip())
    )


def _bot_receipt(info) -> bool:
    return (
        isinstance(info, dict) and type(info.get("id")) is int and info["id"] > 0
        and info.get("is_bot") is True
        and isinstance(info.get("first_name"), str) and bool(info["first_name"].strip())
    )


def _message_receipt(result, target) -> bool:
    if not (
        isinstance(result, dict) and type(result.get("message_id")) is int and result["message_id"] >= 0
        and type(result.get("date")) is int and result["date"] > 0 and isinstance(result.get("chat"), dict)
    ):
        return False
    chat = result["chat"]
    if type(chat.get("id")) is not int or not chat["id"]:
        return False
    if target.startswith("@"):
        username = chat.get("username")
        return isinstance(username, str) and bool(username) and username.casefold() == target[1:].casefold()
    return str(chat["id"]) == target


def _notice_receipt(receipt, target: str, content: str, bot_id: int) -> bool:
    """Confirm only the simple private text response used for a routine notice."""
    if not _message_receipt(receipt, target):
        return False
    chat = receipt["chat"]
    if (chat.get("type") != "private" or chat.get("is_forum", False) is not False
            or chat.get("is_direct_messages", False) is not False):
        return False
    # This operation has no business connection, forwarding, attachments or
    # formatting. A different or richer result is inconclusive, never replayed.
    allowed = {"message_id", "date", "chat", "from", "text", "entities", "has_protected_content"}
    if not receipt.keys() <= allowed:
        return False
    if receipt.get("text", content) != content or receipt.get("entities", []) != []:
        return False
    if "has_protected_content" in receipt and receipt["has_protected_content"] is not True:
        return False
    if "from" not in receipt:
        return True
    sender = receipt["from"]
    return (isinstance(sender, dict) and sender.get("is_bot") is True
            and type(sender.get("id")) is int and sender["id"] == bot_id)


class TelegramConnector(BaseConnector):
    """Telegram Bot API Connector mit Polling-Runtime.

    Unterstützte Features:
    - Nachrichten senden (Text, Markdown-Fallback auf Plain)
    - Nachrichten empfangen via getUpdates (Long-Polling)
    - Optionaler Owner-Filter (nur Nachrichten von einer Chat-ID)
    - Threaded Polling mit Stop-Event
    - Retry-Logik bei Netzwerkfehlern
    """

    API_BASE = "https://api.telegram.org/bot{token}/{method}"

    def __init__(self, config: ConnectorConfig,
                 secret_adapter: Optional[SecretAdapter] = None):
        super().__init__(config, secret_adapter)
        self._bot_token = self._resolve_secret(config.auth_config, "bot_token")
        owner = config.options.get("owner_chat_id", "")
        self._owner_chat_id = str(owner)
        self._default_recipient = _target_chat(owner)
        self._last_update_id = int(config.auth_config.get("last_update_id", 0))
        self._bot_info = None
        self._state_lock = threading.Lock()
        self._connection = None

    def connect(self) -> bool:
        """Verbindung prüfen. Späte Antworten dürfen keine getrennte Verbindung reaktivieren."""
        with self._state_lock:
            self._bot_info = None
            self._connection = None
            if not isinstance(self._bot_token, str) or not self._bot_token.strip():
                self._status = ConnectorStatus.ERROR
                return False
            self._status = ConnectorStatus.CONNECTING
            self._connection = connection = object()

        try:
            result = self._api_call("getMe", connection=connection)
        except Exception:
            result = None

        with self._state_lock:
            if self._connection is not connection:
                return False
            if not _bot_receipt(result):
                self._connection = None
                self._status = ConnectorStatus.ERROR
                return False
            self._bot_info = result
            self._status = ConnectorStatus.CONNECTED
            return True

    def disconnect(self) -> bool:
        """Polling und weitere Sendeversuche stoppen."""
        with self._state_lock:
            self._connection = None
            self._bot_info = None
            self._status = ConnectorStatus.DISCONNECTED
        return True

    def send_message(self, recipient: str, content: str,
                     attachments: Optional[List[str]] = None) -> bool:
        """Nach erfolgreichem connect() an den gewählten Chat senden.

        Ohne Empfänger gilt die konfigurierte Chat-ID. Nur abgewiesenes Markdown
        wird im selben Verbindungszyklus einmal als Klartext wiederholt.
        """
        self._warn_attachments_unsupported(attachments)
        target = self._default_recipient if recipient == "" else _target_chat(recipient)
        with self._state_lock:
            connection = self._connection
            if not target or connection is None or self._status != ConnectorStatus.CONNECTED:
                return False
        try:
            params = {"chat_id": target, "text": content}
            result = self._api_call("sendMessage", {**params, "parse_mode": "Markdown"}, retries=1, connection=connection)
            if result is _MARKUP_REJECTED:
                with self._state_lock:
                    if self._connection is not connection:
                        return False
                result = self._api_call("sendMessage", params, retries=1, connection=connection)
            return _message_receipt(result, target)
        except Exception as exc:
            print(f"[Telegram send_message Error] {type(exc).__name__}", file=sys.stderr)
            return False

    def private_inbox(self, *, owner: str, expected_bot_id: int):
        """Open an explicitly acknowledged private queue on this connection."""
        from .telegram_inbox import PrivateInbox

        return PrivateInbox(self, owner, expected_bot_id)

    def send_private_notice(self, recipient: str, content: str, *, expected_bot_id: int) -> bool:
        """Try one plain-text notice for the explicitly selected private chat and bot.

        Callers must obtain permission first. A false result can also mean that the
        response was lost. Never retry a notice solely on that basis.
        """
        target = _target_chat(recipient)
        if (target != self._default_recipient or not 1 <= len(target) <= 16
                or not target.isascii() or not target.isdigit() or target.startswith("0") or int(target) >= 2 ** 52
                or type(expected_bot_id) is not int or not 0 < expected_bot_id < 2 ** 52
                or not isinstance(content, str) or not content.strip() or len(content) > 4096):
            return False
        with self._state_lock:
            connection = self._connection
            if (connection is None or self._status != ConnectorStatus.CONNECTED
                    or not _bot_receipt(self._bot_info) or self._bot_info["id"] != expected_bot_id):
                return False
        try:
            content.encode("utf-8")
            receipt = self._api_call("sendMessage", {"chat_id": target, "text": content},
                                     retries=1, connection=connection)
            return _notice_receipt(receipt, target, content, expected_bot_id)
        except Exception:
            return False

    def get_messages(self, since: Optional[str] = None,
                     limit: int = 50) -> List[Message]:
        """Neue Nachrichten via getUpdates abrufen (Long-Polling, 30s).

        Wenn owner_chat_id gesetzt: Nachrichten anderer Chats werden ignoriert.
        """
        return list(self._messages(self._active_connection(), limit, None))

    def _active_connection(self):
        with self._state_lock:
            return self._connection if self._status == ConnectorStatus.CONNECTED else None

    def _current(self, connection, stop_event):
        return (
            connection is not None and connection is self._active_connection()
            and (stop_event is None or not stop_event.is_set())
        )

    def _messages(self, connection, limit, stop_event):
        if not self._current(connection, stop_event):
            return
        try:
            params = {
                "offset": self._last_update_id + 1,
                "limit": min(limit, 100),
                "timeout": 30,
            }
            result = self._api_call("getUpdates", params, timeout=40, connection=connection, stop_event=stop_event)
            if not isinstance(result, list):
                return

            for update in result:
                with self._state_lock:
                    if connection is not self._connection or (stop_event and stop_event.is_set()):
                        return
                    self._last_update_id = max(self._last_update_id, update.get("update_id", 0))

                msg = update.get("message")
                if not msg:
                    continue

                chat = msg.get("chat", {})
                sender_id = str(chat.get("id", ""))

                # Owner-Filter
                if self._owner_chat_id and sender_id != self._owner_chat_id:
                    continue

                from_user = msg.get("from", {})
                sender_name = (
                    from_user.get("first_name", "") + " "
                    + from_user.get("last_name", "")
                ).strip()

                content = msg.get("text", "") or msg.get("caption", "")
                if not content:
                    continue

                yield Message(
                    channel="telegram",
                    sender=sender_id,
                    content=content,
                    timestamp=datetime.fromtimestamp(
                        msg.get("date", 0)).isoformat(),
                    direction="in",
                    message_id=str(msg.get("message_id", "")),
                    metadata={
                        "chat_type": chat.get("type", ""),
                        "sender_name": sender_name,
                        "update_id": update.get("update_id", 0),
                    },
                )
        except Exception as exc:
            print(f"[Telegram get_messages Error] {type(exc).__name__}", file=sys.stderr)

    # ------------------------------------------------------------------
    # Polling Runtime
    # ------------------------------------------------------------------

    def poll_loop(self, on_message: Callable[[Message], None],
                  interval: float = 5.0,
                  stop_event: Optional[threading.Event] = None) -> None:
        """Blockierender Polling-Loop. Ruft on_message() für jede neue Nachricht auf.

        Args:
            on_message: Callback der für jede eingehende Nachricht aufgerufen wird.
            interval:   Sekunden zwischen Polls (Standard: 5).
            stop_event: threading.Event zum Stoppen von außen.
        """
        self._poll(self._active_connection(), on_message, interval, stop_event or threading.Event())

    def _poll(self, connection, on_message, interval, stop_event):
        while self._current(connection, stop_event):
            for msg in self._messages(connection, 50, stop_event):
                if not self._current(connection, stop_event):
                    return
                try:
                    on_message(msg)
                except Exception as exc:
                    print(f"[Telegram on_message callback Error] {type(exc).__name__}", file=sys.stderr)
            if not self._current(connection, stop_event) or stop_event.wait(interval):
                return

    def poll_threaded(
        self,
        on_message: Callable[[Message], None],
        interval: float = 5.0,
    ) -> Tuple[threading.Thread, threading.Event]:
        """Startet Polling in eigenem Daemon-Thread.

        Returns:
            (Thread, StopEvent) — StopEvent.set() hält den Loop an.
        """
        stop_event = threading.Event()
        thread = threading.Thread(
            target=self._poll,
            args=(self._active_connection(), on_message, interval, stop_event),
            daemon=True,
            name="connectors-telegram-poll",
        )
        thread.start()
        return thread, stop_event

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _api_call(self, method: str, params: Optional[dict] = None,
                  retries: int = 3, timeout: int = 15, *, connection, stop_event=None):
        """Telegram Bot API aufrufen (urllib, mit Retry bei Netzwerkfehlern).

        Args:
            method:  Telegram-Methode (z.B. "sendMessage").
            params:  Parameter als dict (optional).
            retries: Anzahl Wiederholungsversuche.
            timeout: HTTP-Timeout in Sekunden (bei Long-Polling höher setzen).
            connection: Kennung des Verbindungsversuchs oder der aktiven Verbindung.
            stop_event: Optionales Abbruchsignal für das Polling.

        Returns:
            API-Result-Objekt, _MARKUP_REJECTED bei abgewiesenem Markdown oder None bei Fehler.
        """
        url = self.API_BASE.format(token=self._bot_token, method=method)

        for attempt in range(retries):
            if params:
                data = json.dumps(params, ensure_ascii=False).encode("utf-8")
                req = urllib.request.Request(
                    url, data=data,
                    headers={"Content-Type": "application/json; charset=utf-8"},
                )
            else:
                req = urllib.request.Request(url)

            # Letzter Zustandsabgleich nach dem Aufbau, auch vor jedem neuen Versuch.
            with self._state_lock:
                if connection is None or connection is not self._connection or (stop_event and stop_event.is_set()):
                    return None
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = json.loads(resp.read().decode("utf-8"), object_pairs_hook=_unique_fields)
                    if not isinstance(body, dict):
                        return None
                    if body.get("ok") is True and "error_code" not in body and "error" not in body:
                        return body.get("result")
                    if _markup_rejected(method, params, body):
                        return _MARKUP_REJECTED
                    if attempt == retries - 1:
                        print(f"[Telegram API Error] {method}", file=sys.stderr)
                    return None
            except ValueError:
                return None
            except urllib.error.HTTPError as e:
                if method == "sendMessage" and e.code == 400 and params and params.get("parse_mode"):
                    try:
                        with e:
                            raw = e.read(8193)
                            if len(raw) > 8192:
                                return None
                            body = json.loads(raw, object_pairs_hook=_unique_fields)
                    except (ValueError, OSError):
                        return None
                    if _markup_rejected(method, params, body):
                        return _MARKUP_REJECTED
                if e.code < 500:
                    print(f"[Telegram HTTP Error] {method}: HTTP {e.code}",
                          file=sys.stderr)
                    return None
                if attempt == retries - 1:
                    print(f"[Telegram HTTP Error] {method}: HTTP {e.code}",
                          file=sys.stderr)
                    return None
                time.sleep(2 * (attempt + 1))
            except urllib.error.URLError:
                if attempt == retries - 1:
                    print(f"[Telegram Network Error] {method}",
                          file=sys.stderr)
                    return None
                time.sleep(2 * (attempt + 1))
            except socket.timeout:
                if method == "getUpdates":
                    return []
                if attempt == retries - 1:
                    print(f"[Telegram Timeout] {method}", file=sys.stderr)
                    return None
                time.sleep(2 * (attempt + 1))
            except Exception as e:
                if attempt < retries - 1:
                    time.sleep(2 * (attempt + 1))
                    continue
                print(f"[Telegram Exception] {method}: {type(e).__name__}",
                      file=sys.stderr)
                return None

        return None
