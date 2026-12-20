"""Reading a .swu without unpacking it.

A .swu is a newc cpio archive: sw-description first, then the files it names
(the rootfs .tar.gz, the bootloader capsule, the ESP archive, the Lua
script).  Gate 1 needs a few files from inside the rootfs, and the sha256 of
every payload, so the rootfs is streamed once and hashed while it is read.
"""

import hashlib
import tarfile


def _pad4(n):
    return (n + 3) & ~3


def cpio_members(f):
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


def read_member(f, members, name):
    """The whole content of one (small) member, or None if it is absent."""
    if name not in members:
        return None
    off, size = members[name]
    f.seek(off)
    return f.read(size)


class MemberReader:
    """File-like view of one cpio member that hashes what it reads."""

    def __init__(self, f, offset, size):
        f.seek(offset)
        self.f = f
        self.left = size
        self.sha = hashlib.sha256()

    def read(self, n=-1):
        if n is None or n < 0 or n > self.left:
            n = self.left
        b = self.f.read(n)
        self.left -= len(b)
        self.sha.update(b)
        return b

    def finish(self):
        """Read (and hash) the rest; return the sha256 of the whole member."""
        while self.left:
            if not self.read(8 << 20):
                break
        return self.sha.hexdigest()


def member_sha256(f, members, name):
    return MemberReader(f, *members[name]).finish()


def scan_rootfs(reader, read, exist):
    """Look for a few files in a streamed rootfs .tar.gz.

    read:  paths (without "./") whose content is returned
    exist: paths only reported with their mode, type and size
    Returns {path: {"mode", "isfile", "size", ["data"]}} for those found.
    """
    found = {}
    with tarfile.open(fileobj=reader, mode="r|gz") as t:
        for m in t:
            name = m.name[2:] if m.name.startswith("./") else m.name
            if name in read or name in exist:
                info = {"mode": m.mode, "isfile": m.isfile(), "size": m.size}
                if name in read and m.isfile():
                    info["data"] = t.extractfile(m).read()
                found[name] = info
    return found
