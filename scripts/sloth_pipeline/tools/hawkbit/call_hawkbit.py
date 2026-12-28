"""One request to hawkBit (its Management API).  The other files here all use this one."""

import base64
import http.client
import json
from urllib.parse import urlsplit


class HawkbitUnreachable(Exception):
    """hawkBit did not answer.  Trying again later can help."""


class HawkbitRefused(Exception):
    """hawkBit answered with an error.  Trying again does not help."""


def call_hawkbit(server, method, path, data=None):
    """Send data as JSON; return the answer as Python values."""
    body = None if data is None else json.dumps(data).encode()
    return send_to_hawkbit(server, method, path, body, {"Content-Type": "application/json"})


def send_to_hawkbit(server, method, path, body, headers, timeout=60):
    """call_hawkbit() for a body that is no JSON: bytes, or an iterable of bytes."""
    url = urlsplit(server.url)
    connect = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    connection = connect(url.netloc, timeout=timeout)
    login = base64.b64encode(f"{server.user}:{server.password}".encode()).decode()
    try:
        connection.request(method, f"/rest/v1/{path}", body,
                           {"Authorization": f"Basic {login}", **headers})
        response = connection.getresponse()
        text = response.read().decode(errors="replace")
    except (OSError, http.client.HTTPException) as e:
        raise HawkbitUnreachable(f"hawkBit does not answer: {str(e) or type(e).__name__}") from None
    finally:
        connection.close()
    if response.status >= 500:
        raise HawkbitUnreachable(f"hawkBit has a problem: HTTP {response.status}")
    if response.status == 401:
        raise HawkbitRefused("hawkBit does not accept the login")
    if response.status >= 400:
        raise HawkbitRefused(f"hawkBit refused {method} {path}: HTTP {response.status} "
                             f"{_message_of(text)}".rstrip())
    return json.loads(text) if text else None


def _message_of(text):
    """The message in an error answer.  Not the whole answer: it could hold a token."""
    try:
        return json.loads(text).get("message", "")
    except (ValueError, AttributeError):
        return ""
