"""The outer archive: a .swu is a newc cpio, sw-description first."""

import hashlib


def _pad4(n):
    return (n + 3) & ~3


def list_cpio_members(f):
    """Return {name: (offset, size)} for the members of a newc cpio archive."""
    members = {}
    pos = 0
    while True:
        f.seek(pos)
        hdr = f.read(110)
        if len(hdr) < 110 or hdr[:6] not in (b"070701", b"070702"):
            raise ValueError(f"not a .swu (newc cpio) archive: bad header at offset {pos}")
        size = int(hdr[54:62], 16)
        namesize = int(hdr[94:102], 16)
        name = f.read(namesize)[:-1].decode()
        data = pos + _pad4(110 + namesize)
        if name == "TRAILER!!!":
            return members
        members[name] = (data, size)
        pos = _pad4(data + size)


def read_cpio_member(f, members, name):
    """The whole content of one (small) member, or None if it is absent."""
    if name not in members:
        return None
    off, size = members[name]
    f.seek(off)
    return f.read(size)


class CpioMemberReader:
    """File-like view of one cpio member that hashes what it reads."""

    def __init__(self, f, offset, size):
        f.seek(offset)
        self._f = f
        self._left = size
        self._sha = hashlib.sha256()

    def read(self, n=-1):
        if n is None or n < 0 or n > self._left:
            n = self._left
        b = self._f.read(n)
        self._left -= len(b)
        self._sha.update(b)
        return b

    def finish(self):
        """Read (and hash) the rest; return the sha256 of the whole member."""
        while self._left:
            if not self.read(8 << 20):
                break
        return self._sha.hexdigest()
