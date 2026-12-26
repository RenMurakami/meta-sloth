"""Small helpers shared by the other modules."""

import hashlib
import json
import os
import sys
from pathlib import Path


class Stop(SystemExit):
    """What die() raises: exit status 2, and the message for who wants to pass it on."""

    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg


def die(msg):
    """Stop with a configuration or usage error (exit status 2)."""
    print(f"sloth-pipeline: {msg}", file=sys.stderr)
    raise Stop(msg)


def human(n):
    """A byte count in decimal units, as shown in reports: 1.03 GB."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1000
    return str(n)


def write_json(path, obj):
    """Write JSON through a temporary file, so a crash never leaves half a file."""
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n")
    os.replace(tmp, path)


def copy_hashed(src, dst):
    """Copy src to dst and return the sha256 of what was copied."""
    h = hashlib.sha256()
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            b = fi.read(8 << 20)
            if not b:
                break
            h.update(b)
            fo.write(b)
    if dst.stat().st_size != Path(src).stat().st_size:
        raise OSError(f"short copy: {dst}")
    return h.hexdigest()
