"""Hiding private values in a log.  Everyone can read what is shown on GitHub.

Hiding too much does no harm, so in doubt a match is hidden.
"""

import re

_OCTET = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
HASH_ID = r"(?:5|6|7|y|gy|2[aby])"
# (what to look for, what to write instead), applied in this order.
_PATTERNS = [(re.compile(regex), new) for regex, new in (
    (r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
     "<private-key>"),
    # A crypt(3) hash.  In shell code the $ signs have a backslash.
    (r"\\*\$" + HASH_ID + r"\\*\$[^\s'\"\]:;]+", "<password-hash>"),
    (r"(?:gh[pousr]_|github_pat_|tskey-)[\w-]+", "<token>"),
    (r"(?i)\b(psk|passphrase|password)=(?:\"[^\"]*\"|'[^']*'|[^\s\"']+)", r"\1=<hidden>"),
    (r"(?i)\b(ssid\s*[=:]\s*|ssid\s+(?=[\"']))(?:\"[^\"]*\"|'[^']*'|[^\s\"']+)", r"\1<wifi-name>"),
    (r"(?i)([/\\]Users[/\\])[^/\\\s]+", r"\1<user>"),
    (r"(?i)\b[\w-]+(?:\.[\w-]+)?\.ts\.net\b", "<tailnet-name>"),
    # Not systemd units such as wpa_supplicant@wlan0.service.
    (r"\b[\w.+-]+@(?:[\w-]+\.)+(?!(?:service|socket|target|timer|mount|device|slice)\b)"
     r"[A-Za-z]{2,}\b", "<e-mail>"),
    (r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", "<mac>"),
    (r"(?i)(?<![\w:])(?:fe80|f[cd][0-9a-f]{2}|[23][0-9a-f]{3}):(?:[0-9a-f]{0,4}:){1,7}"
     r"[0-9a-f]{0,4}", "<ip>"),
    # Home networks and Tailscale: always.
    (r"(?<!\d)(?:192\.168|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?!\d)",
     "<ip>"),
    # Any other IPv4 address, but not a version such as tensorrt-core/10.16.2.10-1.
    (r"(?<![\w.-])(?!127\.|0\.0\.0\.0)" + _OCTET + r"(?:\." + _OCTET + r"){3}(?!\.?\w|[-+]\w)",
     "<ip>"),
)]


def mask_private_values(text, values):
    """The text without private values.  The number of lines can only change in a key."""
    lower = text.lower()
    for value, new in values:
        if value.lower() not in lower:  # much faster than the search below
            continue
        # Whole words only: a user called "ren" must not change "rendering".
        text = re.sub(r"(?i)(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])",
                      lambda _, new=new: new, text)
    for regex, new in _PATTERNS:
        text = regex.sub(new, text)
    return text
