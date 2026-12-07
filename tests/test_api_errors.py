"""Tests for how the cloud client classifies a failed request.

The cloud coordinator raises UpdateFailedUnreachable only when
``is_unreachable`` is true, so these cases decide whether core logs a failure
once at info level or at error level. They run without Home Assistant.
"""

from __future__ import annotations

import asyncio
import importlib.util
import ssl
import sys
from pathlib import Path

import aiohttp
import pytest
from aiohttp.client_reqrep import ConnectionKey

_PATH = Path(__file__).parents[1] / "custom_components" / "kidde_homesafe" / "api.py"
_spec = importlib.util.spec_from_file_location("kidde_api", _PATH)
assert _spec is not None and _spec.loader is not None
api = importlib.util.module_from_spec(_spec)
sys.modules["kidde_api"] = api
_spec.loader.exec_module(api)

_KEY = ConnectionKey("api.example.invalid", 443, True, True, None, None, None, None)


def _wrapped(cause: BaseException | None) -> Exception:
    """Return the client error as the client raises it for this cause."""
    err = api.KiddeClientCommunicationError("failure")
    err.__cause__ = cause
    return err


@pytest.mark.parametrize(
    "cause",
    [
        aiohttp.ClientConnectorDNSError(_KEY, OSError(-2, "Name or service not known")),
        aiohttp.ClientConnectorError(_KEY, ConnectionRefusedError(111, "refused")),
        aiohttp.ServerDisconnectedError(),
        aiohttp.ServerTimeoutError("read timed out"),
        TimeoutError(),
        # A TLS error after the handshake is a dropped connection.
        aiohttp.ClientOSError(1, "record layer failure"),
    ],
    ids=["dns", "refused", "disconnected", "server_timeout", "timeout", "dropped_tls"],
)
def test_connection_failures_are_unreachable(cause: BaseException) -> None:
    assert api.is_unreachable(_wrapped(cause)) is True


def test_dropped_connection_caused_by_ssl_error_is_unreachable() -> None:
    """Only the direct cause counts, as aiohttp raises it after the handshake."""
    cause = aiohttp.ClientOSError(1, "record layer failure")
    cause.__cause__ = ssl.SSLError(1, "record layer failure")
    assert api.is_unreachable(_wrapped(cause)) is True


@pytest.mark.parametrize(
    "cause",
    [
        aiohttp.ClientConnectorCertificateError(
            _KEY, ssl.SSLCertVerificationError(1, "CERTIFICATE_VERIFY_FAILED")
        ),
        aiohttp.ClientConnectorSSLError(_KEY, ssl.SSLError(1, "WRONG_VERSION_NUMBER")),
        ssl.SSLCertVerificationError(1, "CERTIFICATE_VERIFY_FAILED"),
        aiohttp.ServerFingerprintMismatch(b"a", b"b", "api.example.invalid", 443),
    ],
    ids=["certificate", "handshake", "bare_ssl", "fingerprint"],
)
def test_tls_failures_stay_errors(cause: BaseException) -> None:
    assert api.is_unreachable(_wrapped(cause)) is False


@pytest.mark.parametrize(
    "cause",
    [None, aiohttp.ClientPayloadError("Response payload is not completed")],
    ids=["http_status", "payload"],
)
def test_answers_stay_errors(cause: BaseException | None) -> None:
    assert api.is_unreachable(_wrapped(cause)) is False


class _FailingSession:
    """A session whose every request fails with one exception."""

    def __init__(self, error: BaseException) -> None:
        self._error = error

    def request(self, *args: object, **kwargs: object) -> _FailingSession:
        return self

    async def __aenter__(self) -> None:
        raise self._error

    async def __aexit__(self, *args: object) -> None:
        return None


class _Response:
    def __init__(self, status: int) -> None:
        self.status = status


class _StatusSession(_FailingSession):
    """A session that answers every request with one HTTP status."""

    def __init__(self, status: int) -> None:
        self._status = status

    async def __aenter__(self) -> _Response:
        return _Response(self._status)


def _client_error(session: object) -> Exception:
    client = api.KiddeClient({}, session)  # type: ignore[arg-type]
    with pytest.raises(api.KiddeClientCommunicationError) as exc_info:
        asyncio.run(client.get_data(get_events=False))
    return exc_info.value


def test_client_keeps_the_cause_of_a_dns_failure() -> None:
    error = aiohttp.ClientConnectorDNSError(_KEY, OSError(-2, "unknown host"))
    assert api.is_unreachable(_client_error(_FailingSession(error))) is True


def test_client_keeps_the_cause_of_a_certificate_failure() -> None:
    error = aiohttp.ClientConnectorCertificateError(
        _KEY, ssl.SSLCertVerificationError(1, "CERTIFICATE_VERIFY_FAILED")
    )
    err = _client_error(_FailingSession(error))
    assert err.__cause__ is error
    assert api.is_unreachable(err) is False


def test_client_http_error_status_is_an_answer() -> None:
    assert api.is_unreachable(_client_error(_StatusSession(503))) is False
