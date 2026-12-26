"""The rootfs archive inside a .swu."""

import tarfile


def read_files_of_rootfs(reader, read, exist):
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
