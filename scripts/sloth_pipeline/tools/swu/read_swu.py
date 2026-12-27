"""Everything Gate 1 needs of a .swu, read in one pass.

That is a few files from inside the rootfs and the sha256 of every member.  The
rootfs is about 1 GB, so it is streamed once and hashed while it is read.
"""

import tarfile
from typing import NamedTuple

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.tools.swu._read_cpio import (
    CpioMemberReader, list_cpio_members, read_cpio_member)
from sloth_pipeline.tools.swu._read_files_of_rootfs import read_files_of_rootfs


class SwuContent(NamedTuple):
    """The content of a .swu, as far as Gate 1 looks at it."""
    members: list          # names, in the order of the archive
    description: bytes     # sw-description; empty if missing
    signature: bytes       # sw-description.sig; None if missing
    sha256: dict           # {member: sha256}
    rootfs: dict           # what read_files_of_rootfs() found
    rootfs_error: str      # why the rootfs could not be read; empty if it could


def read_swu(path, image, rootfs_name, read, exist):
    """Read the .swu of an image.

    rootfs_name: its rootfs archive; read, exist: see read_files_of_rootfs().
    Raises ValueError if it is no .swu.
    """
    with open(path, "rb", buffering=1 << 20) as f:
        members = list_cpio_members(f)
        rootfs, error, sums = {}, "", {}
        for name in members:
            reader = CpioMemberReader(f, *members[name])
            if name == rootfs_name:
                print(f"  reading the {image} rootfs from the .swu "
                      f"({bytes_to_readable(members[name][1])}) ...", flush=True)
                try:
                    rootfs = read_files_of_rootfs(reader, read, exist)
                except (tarfile.TarError, OSError, EOFError) as e:
                    error = f"cannot read {name}: {e}"
            sums[name] = reader.finish()
        return SwuContent(list(members), read_cpio_member(f, members, "sw-description") or b"",
                          read_cpio_member(f, members, "sw-description.sig"), sums, rootfs, error)
