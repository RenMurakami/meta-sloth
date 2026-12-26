"""Copying a big file and hashing it in one pass."""

import hashlib
from pathlib import Path


def copy_and_hash(src, dst):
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
