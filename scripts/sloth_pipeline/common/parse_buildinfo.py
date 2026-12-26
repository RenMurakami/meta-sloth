"""Reading /etc/buildinfo."""

import re


def parse_buildinfo(data):
    """The "NAME = value" lines of /etc/buildinfo as a dict."""
    out = {}
    for line in data.decode(errors="replace").splitlines():
        k, sep, v = line.partition(" = ")
        if sep and re.fullmatch(r"[A-Z0-9_]+", k.strip()):
            out[k.strip()] = v.strip()
    return out
