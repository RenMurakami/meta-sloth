"""Hide private values in a log before it leaves this PC.

The logs that CI shows on GitHub can be read by everyone.  mask() replaces the
values this PC knows (private_values) and everything that looks like an address,
a password hash, a key or a token.  leftovers() then looks again with simpler
rules: a log in which it finds something must not be sent.

Hiding too much does no harm, so in doubt a match is hidden.
"""

import os
import re
import socket
from pathlib import Path

_OCTET = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
_HASH_ID = r"(?:5|6|7|y|gy|2[aby])"

# (what to look for, what to write instead), applied in this order.
PATTERNS = [(re.compile(regex), new) for regex, new in (
    (r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
     "<private-key>"),
    # A crypt(3) hash.  In shell code the $ signs have a backslash.
    (r"\\*\$" + _HASH_ID + r"\\*\$[^\s'\"\]:;]+", "<password-hash>"),
    (r"(?:gh[pousr]_|github_pat_|tskey-)[\w-]+", "<token>"),
    (r"(?i)\b(psk|passphrase|password)=(?:\"[^\"]*\"|'[^']*'|[^\s\"']+)", r"\1=<hidden>"),
    (r"(?i)\b(ssid\s*[=:]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s\"']+)", r"\1<wifi-name>"),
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

# What leftovers() looks for besides the known values.
SIGNS = [(re.compile(regex), label) for regex, label in (
    (r"PRIVATE KEY-----", "private key"),
    (r"\$" + _HASH_ID + r"\\*\$", "password hash"),
    (r"gh[pousr]_\w{20}|github_pat_|tskey-", "token"),
    (r"(?<!\d)192\.168\.\d+\.\d|(?<!\d)100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d",
     "IP address"),
    (r"(?i)fe80::", "IP address"),
)]


def private_values(cfg):
    """[(value, what to write instead)] of this PC, longest first.  Never print them."""
    found = {Path.home().name: "<user>", os.environ.get("USER", ""): "<user>",
             socket.gethostname(): "<pc-name>",
             (cfg.board or "").rpartition("@")[2]: "<board>"}
    for line in _lines(cfg.pwhash):
        found[line] = "<password-hash>"
    for line in _lines(cfg.keys):
        # [options] type key [comment]; every key starts with AAAA.
        key = re.search(r"(AAAA\S+)\s*(.*)", line)
        if key and not line.startswith("#"):
            found[key[1]] = "<ssh-key>"
            found[key[2]] = "<ssh-key-comment>"
    for line in _lines(cfg.sign_key):
        if not line.startswith("-----"):
            found[line] = "<private-key>"
    return sorted(((v, new) for v, new in found.items()
                   if len(v) > 2 and v not in ("root", "localhost")),
                  key=lambda item: -len(item[0]))


def mask(text, values):
    """The text without private values.  The number of lines can only change in a key."""
    lower = text.lower()
    for value, new in values:
        if value.lower() not in lower:  # much faster than the search below
            continue
        # Whole words only: a user called "ren" must not change "rendering".
        text = re.sub(r"(?i)(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])",
                      lambda _, new=new: new, text)
    for regex, new in PATTERNS:
        text = regex.sub(new, text)
    return text


def leftovers(text, values):
    """What is still private in a masked text, by name; empty if it can be sent."""
    lower = text.lower()
    found = {new.strip("<>") for value, new in values
             if len(value) > 5 and value.lower() in lower}
    found |= {label for regex, label in SIGNS if regex.search(text)}
    return sorted(found)


def _lines(path):
    if not path.is_file():
        return []
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]
