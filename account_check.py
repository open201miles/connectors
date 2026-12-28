"""One explicit status check of a configured inbox or calendar, without fetching items."""

from __future__ import annotations

import base64
import http.client
import imaplib
import re
import ssl
import sys
import xml.etree.ElementTree as ET
from contextlib import suppress
from urllib.parse import urlsplit

from .base import ConnectorConfig, SecretAdapter

_TIMEOUT = 8
_MAX_RESPONSE = 64 * 1024
_DAV = "{DAV:}"
_CALENDAR = "{urn:ietf:params:xml:ns:caldav}calendar"
_PROPERTIES = b"""<?xml version="1.0" encoding="utf-8"?>
<D:propfind xmlns:D="DAV:"><D:prop>
<D:resourcetype/><D:current-user-principal/><D:current-user-privilege-set/>
</D:prop></D:propfind>"""


def _require(value):
    if not value:
        raise ValueError("unconfirmed account")


def _endpoint(kind, endpoint):
    _require(kind in ("imap", "caldav") and isinstance(endpoint, str) and len(endpoint) <= 2048)
    _require(re.fullmatch(r"[!-~]+", endpoint) and not any(ch in endpoint for ch in "\\?#@"))
    parsed = urlsplit(endpoint)
    host = parsed.hostname
    _require(host and len(host) <= 253 and all(
        re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
        for label in host.split(".")
    ))
    port = 993 if kind == "imap" else 443
    _require(parsed.netloc.lower() in (host, f"{host}:{port}"))
    if kind == "imap":
        _require(parsed.scheme == "imaps" and parsed.path in ("", "/"))
    else:
        _require(parsed.scheme == "https" and parsed.path.startswith("/") and parsed.path != "/")
        _require("//" not in parsed.path and not any(p in (".", "..") for p in parsed.path.split("/")))
    return host, parsed.path


def configured(config: ConnectorConfig) -> bool:
    """Check only the operator profile. Never open a connection or resolve a secret here."""
    try:
        _endpoint(config.connector_type, config.endpoint)
        _require(config.auth_type == "password_ref" and set(config.auth_config) == {"_secret_refs"})
        refs = config.auth_config["_secret_refs"]
        _require(isinstance(refs, dict) and set(refs) == {"username", "password"})
        _require(all(isinstance(ref, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", ref) for ref in refs.values()))
        return refs["username"] != refs["password"] and (config.connector_type != "imap" or sys.version_info >= (3, 9))
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def _mail(host, username, password):
    _require(re.fullmatch(r"[A-Za-z0-9_@.+-]+", username))
    mail = imaplib.IMAP4_SSL(host, 993, ssl_context=ssl.create_default_context(), timeout=_TIMEOUT)
    try:
        _require(mail.login(username, password)[0] == "OK" and mail.state == "AUTH")
        status, rows = mail.status("INBOX", "(MESSAGES UNSEEN)")
        _require(status == "OK" and len(rows) == 1 and isinstance(rows[0], bytes))
        match = re.fullmatch(
            rb'(?:INBOX|"INBOX") \((MESSAGES|UNSEEN) ([0-9]{1,10}) (MESSAGES|UNSEEN) ([0-9]{1,10})\)',
            rows[0], re.IGNORECASE,
        )
        _require(match)
        counts = {match[1].upper(): int(match[2]), match[3].upper(): int(match[4])}
        _require(0 <= counts[b"UNSEEN"] <= counts[b"MESSAGES"] <= 4294967295)
        return {"service": "mail", "status": "verified", "messages": counts[b"MESSAGES"], "unseen": counts[b"UNSEEN"]}
    finally:
        try:
            mail.logout()
        except Exception:
            with suppress(Exception):
                mail.shutdown()


def _one(parent, tag):
    children = parent.findall(_DAV + tag)
    _require(len(children) == 1)
    return children[0]


def _collection(raw, host, path):
    _require(len(raw) <= _MAX_RESPONSE and b"\0" not in raw)
    decoded = raw.decode("utf-8-sig")
    _require("<!DOCTYPE" not in decoded and "<!ENTITY" not in decoded)
    root = ET.fromstring(decoded)
    _require(root.tag == _DAV + "multistatus")
    resource = _one(root, "response")
    href = (_one(resource, "href").text or "").strip()
    _require(href in (path, f"https://{host}{path}", f"https://{host}:443{path}"))
    _require(resource.find(_DAV + "status") is None)
    properties = {}
    for propstat in resource.findall(_DAV + "propstat"):
        status = (_one(propstat, "status").text or "").strip()
        _require(re.fullmatch(r"HTTP/[0-9]+\.[0-9]+ 200(?: .*)?", status))
        for child in _one(propstat, "prop"):
            _require(child.tag not in properties)
            properties[child.tag] = child
    types = properties[_DAV + "resourcetype"]
    _require(types.find(_DAV + "collection") is not None and types.find(_CALENDAR) is not None)
    principal = properties[_DAV + "current-user-principal"]
    _require(len(principal) == 1 and (_one(principal, "href").text or "").strip())
    privileges = properties[_DAV + "current-user-privilege-set"]
    _require(privileges.find(f"{_DAV}privilege/{_DAV}read") is not None)


def _calendar(host, path, username, password):
    _require(":" not in username)
    basic = base64.b64encode(f"{username}:{password}".encode("ascii")).decode("ascii")
    connection = http.client.HTTPSConnection(host, 443, timeout=_TIMEOUT, context=ssl.create_default_context())
    try:
        connection.request("PROPFIND", path, body=_PROPERTIES, headers={
            "Depth": "0", "Content-Type": "application/xml; charset=utf-8", "Authorization": "Basic " + basic,
        })
        response = connection.getresponse()
        _require(response.status == 207)
        _collection(response.read(_MAX_RESPONSE + 1), host, path)
        return {"service": "calendar", "status": "verified"}
    finally:
        connection.close()


def check_account(config: ConnectorConfig, *, secret_adapter: SecretAdapter) -> dict:
    """Check one preselected profile, without redirects, writes, retries or item data."""
    try:
        _require(configured(config))
        kind = config.connector_type
        host, path = _endpoint(kind, config.endpoint)
        refs = dict(config.auth_config["_secret_refs"])
        username = secret_adapter.get_secret(refs["username"])
        password = secret_adapter.get_secret(refs["password"])
        for value in (username, password):
            _require(isinstance(value, str) and value.strip() and re.fullmatch(r"[ -~]{1,512}", value))
        if kind == "imap":
            return _mail(host, username, password)
        return _calendar(host, path, username, password)
    except Exception:
        # Adapter exceptions and server replies may include private content.
        return {"status": "unavailable"}
