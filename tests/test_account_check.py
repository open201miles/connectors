"""Read-only account checks. All examples use local transport doubles."""

import io
from email.message import Message
import ssl
import sys
from unittest.mock import Mock, patch

import pytest

from connectors.base import ConnectorConfig, SecretAdapter


class Example(SecretAdapter):
    def get_secret(self, key):
        return {"test.user": "person@example.invalid", "test.password": "fixture-example"}[key]


def config(kind, endpoint=None):
    return ConnectorConfig(
        name="demo",
        connector_type=kind,
        endpoint=endpoint or {"imap": "imaps://mail.example.invalid", "caldav": "https://calendar.example.invalid/dav/demo/"}[kind],
        auth_type="password_ref",
        auth_config={"_secret_refs": {"username": "test.user", "password": "test.password"}},
    )


def check(profile, adapter=None):
    from connectors.account_check import check_account

    return check_account(profile, secret_adapter=adapter or Example())


requires_imap_timeout = pytest.mark.skipif(sys.version_info < (3, 9), reason="IMAP timeout support")


def mailbox():
    client = Mock(spec=["login", "status", "logout", "state"])
    client.login.return_value = ("OK", [b"welcome"])
    client.state = "AUTH"
    client.status.return_value = ("OK", [b'"INBOX" (UNSEEN 2 MESSAGES 4)'])
    return client


@requires_imap_timeout
def test_imap_requests_only_inbox_counts():
    client = mailbox()
    with patch("imaplib.IMAP4_SSL", return_value=client) as imap:
        result = check(config("imap"))
    assert result == {"service": "mail", "status": "verified", "messages": 4, "unseen": 2}
    assert [call[0] for call in client.method_calls] == ["login", "status", "logout"]
    client.status.assert_called_once_with("INBOX", "(MESSAGES UNSEEN)")
    assert imap.call_args.args == ("mail.example.invalid", 993)
    assert 0 < imap.call_args.kwargs["timeout"] <= 10
    context = imap.call_args.kwargs["ssl_context"]
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


@pytest.mark.parametrize("reply", [
    ("NO", [b"INBOX (MESSAGES 0 UNSEEN 0)"]),
    ("OK", [b"Other (MESSAGES 0 UNSEEN 0)"]), ("OK", [b"INBOX (MESSAGES 1)"]),
    ("OK", [b"INBOX (MESSAGES 0 UNSEEN 1)"]), ("OK", [b"INBOX (MESSAGES 1 MESSAGES 1)"]),
    ("OK", [b"INBOX (UNSEEN 0 MESSAGES 0)", b"extra"]), ("OK", [b"INBOX (MESSAGES -1 UNSEEN 0)"]),
    ("OK", [b"INBOX (MESSAGES 99999999999 UNSEEN 1)"]), ("OK", [None]), ("BAD", []),
])
@requires_imap_timeout
def test_bad_mail_reply_has_no_counts(reply):
    client = mailbox()
    client.status.return_value = reply
    with patch("imaplib.IMAP4_SSL", return_value=client):
        assert check(config("imap")) == {"status": "unavailable"}
    client.logout.assert_called_once_with()


@pytest.mark.parametrize("login", [("NO", []), OSError("fixture-example"), ("BAD", [b"other"])])
@requires_imap_timeout
def test_login_must_succeed_before_status(login, capsys):
    client = mailbox()
    if isinstance(login, Exception):
        client.login.side_effect = login
    else:
        client.login.return_value = login
    with patch("imaplib.IMAP4_SSL", return_value=client):
        assert check(config("imap")) == {"status": "unavailable"}
    client.status.assert_not_called()
    client.logout.assert_called_once_with()
    assert "fixture-example" not in str(capsys.readouterr())


@requires_imap_timeout
def test_empty_inbox_is_verified():
    client = mailbox()
    client.status.return_value = ("OK", [b"inbox (MESSAGES 0 UNSEEN 0)"])
    with patch("imaplib.IMAP4_SSL", return_value=client):
        assert check(config("imap")) == {"service": "mail", "status": "verified", "messages": 0, "unseen": 0}


DAV = b"""<?xml version="1.0" encoding="utf-8"?>
<D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">
  <D:response>
    <D:href>/dav/demo/</D:href>
    <D:propstat><D:prop>
      <D:resourcetype><D:collection/><C:calendar/></D:resourcetype>
      <D:current-user-principal><D:href>/dav/users/example/</D:href></D:current-user-principal>
      <D:current-user-privilege-set><D:privilege><D:read/></D:privilege></D:current-user-privilege-set>
    </D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>
  </D:response>
</D:multistatus>"""


def caldav(body=DAV, status=207):
    result = io.BytesIO(body)
    result.status = status
    result.length = None
    result.headers = Message()
    client = Mock(spec=["request", "getresponse", "close"])
    client.getresponse.return_value = result
    return client


def test_caldav_checks_metadata_only_on_the_configured_collection():
    client = caldav()
    with patch("http.client.HTTPSConnection", return_value=client) as https:
        result = check(config("caldav"))
    assert result == {"service": "calendar", "status": "verified"}
    assert https.call_args.args == ("calendar.example.invalid", 443)
    context = https.call_args.kwargs["context"]
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert 0 < https.call_args.kwargs["timeout"] <= 10
    assert client.request.call_count == 1
    assert client.request.call_args.args == ("PROPFIND", "/dav/demo/")
    opts = client.request.call_args.kwargs
    assert opts["headers"]["Depth"] == "0"
    assert opts["headers"]["Authorization"].startswith("Basic ")
    assert b"resourcetype" in opts["body"] and b"current-user-principal" in opts["body"]
    assert b"current-user-privilege-set" in opts["body"] and b"calendar-data" not in opts["body"]
    client.close.assert_called_once_with()


@pytest.mark.parametrize(("status", "data"), [
    (200, DAV), (301, DAV), (401, DAV), (403, DAV), (500, DAV),
    (207, b""), (207, b"\xff"), (207, DAV + b" " * 65536),
    (207, DAV.replace(b"/dav/demo/", b"/dav/other/")),
    (207, DAV.replace(b"HTTP/1.1 200", b"HTTP/1.1 403")),
    (207, DAV.replace(b"<C:calendar/>", b"")),
    (207, DAV.replace(b"<D:collection/>", b"")),
    (207, DAV.replace(b"<D:read/>", b"<D:write/>")),
    (207, DAV.replace(b"<D:href>/dav/users/example/</D:href>", b"<D:unauthenticated/>")),
    (207, DAV.replace(b"urn:ietf:params:xml:ns:caldav", b"other")),
    (207, DAV.replace(b"<D:multistatus ", b"<!DOCTYPE multistatus><D:multistatus ")),
])
def test_unconfirmed_calendar_never_reports_a_connection(status, data):
    client = caldav(data, status)
    with patch("http.client.HTTPSConnection", return_value=client):
        assert check(config("caldav")) == {"status": "unavailable"}
    assert client.request.call_count == 1
    client.close.assert_called_once_with()


@pytest.mark.parametrize(("kind", "endpoint"), [
    ("imap", "imap://mail.example.invalid"), ("imap", "imaps://mail.example.invalid/example"),
    ("imap", "imaps://person@mail.example.invalid"), ("imap", "imaps://mail.example.invalid:143"),
    ("caldav", "http://calendar.example.invalid/dav/"), ("caldav", "https://calendar.example.invalid/"),
    ("caldav", "https://calendar.example.invalid/dav/?item=1"), ("caldav", "https://example.invalid:8000/dav/"),
    ("caldav", "https://person@calendar.example.invalid/dav/"), ("caldav", " https://calendar.example.invalid/dav/"),
])
def test_unusable_profile_does_not_resolve_any_secret(kind, endpoint):
    resolver = Mock(spec=SecretAdapter)
    with patch("imaplib.IMAP4_SSL") as imap, patch("http.client.HTTPSConnection") as https:
        assert check(config(kind, endpoint), resolver) == {"status": "unavailable"}
    resolver.get_secret.assert_not_called()
    imap.assert_not_called()
    https.assert_not_called()


@pytest.mark.parametrize("kind", ["imap", "caldav"])
@pytest.mark.parametrize("failure", ["wrong-type", "empty", "wrong-reference", "exception", "inline", "bad-user"])
def test_account_requires_explicit_references_and_a_valid_adapter(kind, failure):
    profile = config(kind)
    resolver = Mock(spec=SecretAdapter)
    resolver.get_secret.return_value = ""
    if failure == "wrong-type":
        profile.auth_type = "none"
    if failure == "wrong-reference":
        profile.auth_config["_secret_refs"].pop("password")
    if failure == "inline":
        profile.auth_config["password"] = "fixture-example"
    if failure == "bad-user":
        resolver.get_secret.side_effect = ["A\nB", "fixture-example"]
    if failure == "exception":
        resolver.get_secret.side_effect = OSError("fixture-example")
    with patch("imaplib.IMAP4_SSL") as imap, patch("http.client.HTTPSConnection") as https:
        assert check(profile, resolver) == {"status": "unavailable"}
    imap.assert_not_called()
    https.assert_not_called()
    if failure in ("wrong-reference", "inline", "wrong-type"):
        resolver.get_secret.assert_not_called()

def test_configuration_check_never_performs_a_network_request_or_resolves_any_reference():
    from connectors.account_check import configured

    with patch("imaplib.IMAP4_SSL") as imap, patch("http.client.HTTPSConnection") as https:
        assert configured(config("caldav")) is True
        assert configured(config("imap")) is (sys.version_info >= (3, 9))
    imap.assert_not_called()
    https.assert_not_called()


def test_runtime_without_imap_timeouts_declines_before_lookup(monkeypatch):
    from connectors import account_check

    resolver = Mock(spec=SecretAdapter)
    monkeypatch.setattr(account_check, "sys", Mock(version_info=(3, 8)))
    assert check(config("imap"), resolver) == {"status": "unavailable"}
    resolver.get_secret.assert_not_called()

def _wire_result(body, headers):
    import http.client

    socket = Mock()
    socket.makefile.return_value = io.BytesIO(
        b"HTTP/1.1 207 Multi-Status\r\n" + headers + b"\r\n\r\n" + body)
    response = http.client.HTTPResponse(socket, method="PROPFIND")
    response.begin()
    client = Mock(spec=["request", "getresponse", "close"])
    client.getresponse.return_value = response
    with patch("http.client.HTTPSConnection", return_value=client):
        result = check(config("caldav"))
    client.close.assert_called_once_with()
    return result


@pytest.mark.parametrize("extra", [1, 100, 65536])
def test_an_incomplete_response_is_unconfirmed_even_when_the_xml_is_complete(extra):
    assert _wire_result(DAV, b"Content-Length: %d" % (len(DAV) + extra)) == {"status": "unavailable"}


@pytest.mark.parametrize("header", [
    b"Content-Length: unknown", b"Content-Length: -1", b"Content-Length: +%d" % len(DAV),
    b"Content-Length: %d\r\nContent-Length: 1" % len(DAV),
    b"Transfer-Encoding: unknown",
])
def test_unclear_body_framing_is_unconfirmed(header):
    assert _wire_result(DAV, header) == {"status": "unavailable"}


@pytest.mark.parametrize("framing", ["length", "close", "chunked"])
def test_known_complete_responses_are_accepted(framing):
    header = b"Content-Length: %d" % len(DAV)
    body = DAV
    if framing == "close":
        header = b"Connection: close"
    if framing == "chunked":
        header = b"Transfer-Encoding: chunked"
        body = (b"%x\r\n" % len(DAV)) + DAV + b"\r\n0\r\n\r\n"
    assert _wire_result(body, header) == {"service": "calendar", "status": "verified"}


@pytest.mark.parametrize(("old", "new"), [
    (b"</D:response>", b"<D:error><D:need-privileges/></D:error></D:response>"),
    (b"</D:propstat>", b"<D:error><D:need-privileges/></D:error></D:propstat>"),
    (b"/dav/users/example/", b"not a link"), (b"/dav/users/example/", b"relative"),
    (b"/dav/users/example/", b"/dav/user/with spaces"), (b"/dav/users/example/", b"//no-path"),
    (b"/dav/users/example/", b"/dav/users/%ZZ"), (b"/dav/users/example/", b"///"),
    (b"/dav/users/example/", b"/user/<D:unauthenticated/>"),
    (b"200 OK", b"200 OK<D:status>HTTP/1.1 403</D:status>"),
    (b"/dav/demo/", b"/dav/demo/<D:href>/dav/other/</D:href>"),
    (b"<D:read/>", b"<D:read><D:write/></D:read>"),
    (b"<D:read/>", b"<D:read/><D:write/>"),
    (b"<C:calendar/>", b"<C:calendar>unconfirmed</C:calendar>"),
    (b"<D:collection/>", b"<D:collection/><D:collection/>"),
    (b"</D:prop>", b"</D:prop><D:status>HTTP/1.1 403 Forbidden</D:status>"),
    (b"</D:prop>", b"<D:status>HTTP/1.1 403 Forbidden</D:status></D:prop>"),
    (b"</D:multistatus>", b"<D:status>HTTP/1.1 403</D:status></D:multistatus>"),
])
def test_inconsistent_multistatus_cannot_confirm_access(old, new):
    assert DAV.count(old) == 1
    assert _wire_result(DAV.replace(old, new), b"Connection: close") == {"status": "unavailable"}


@pytest.mark.parametrize("principal", [b"/dav/user%20one/", b"https://calendar.example.invalid/dav/users/1/"])
def test_valid_principals_and_additional_privileges_remain_supported(principal):
    xml = DAV.replace(b"/dav/users/example/", principal).replace(
        b"</D:privilege>", b"</D:privilege><D:privilege><D:write/></D:privilege>")
    assert _wire_result(xml, b"Connection: close") == {"status": "verified", "service": "calendar"}

@pytest.mark.parametrize("where", [b"response", b"multistatus", b"propstat"])
def test_a_location_for_another_resource_is_not_confirmation(where):
    end = b"</D:" + where + b">"
    body = DAV.replace(end, b"<D:location><D:href>/other/</D:href></D:location>" + end)
    assert _wire_result(body, b"Connection: close") == {"status": "unavailable"}


def test_additional_successful_property_groups_are_valid():
    body = DAV.replace(b"</D:resourcetype>", b"</D:resourcetype></D:prop><D:status>HTTP/1.1 200 OK"
                       b"</D:status></D:propstat><D:propstat><D:prop>")
    assert _wire_result(body, b"Connection: close") == {"service": "calendar", "status": "verified"}
