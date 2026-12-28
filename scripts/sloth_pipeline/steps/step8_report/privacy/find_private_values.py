"""The private values this PC knows."""

import os
import re
import socket
from pathlib import Path


def find_private_values(cfg):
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
    for line in _lines(cfg.hawkbit_login):
        name, _, value = line.partition("=")
        if "PASSWORD" in name:
            found[value.strip("'\"")] = "<server-password>"
    return sorted(((v, new) for v, new in found.items()
                   if len(v) > 2 and v not in ("root", "localhost")),
                  key=lambda item: -len(item[0]))


def _lines(path):
    if not path.is_file():
        return []
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]
