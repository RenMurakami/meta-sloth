"""The files of a build that the archive keeps."""

import hashlib
from pathlib import Path

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable

# The rootfs tarball is inside the .swu; the tegraflash bundle (2.5 GB) only
# with --tegraflash.
_ARCHIVED = ("swu", "manifest", "spdx", "testdata")


def save_build_outputs(outputs, stage, img, tegraflash):
    """Copy the outputs of one image into the stage directory and note them in img.

    outputs: from find_build_outputs(); img: the image in build.json.  Returns the
    lines for SHA256SUMS.
    """
    sums = []
    img["files"] = {}
    for key in _ARCHIVED + (("tegraflash",) if tegraflash else ()):
        if not outputs[key].exists():
            continue
        dst = stage / outputs[key].name
        size = bytes_to_readable(outputs[key].stat().st_size)
        print(f"  archiving {dst.name} ({size})", flush=True)
        sums.append(f"{_copy_with_checksum(outputs[key], dst)}  {dst.name}")
        img["files"][key] = dst.name
    if "swu" in img["files"]:
        img["swu_size"] = (stage / img["files"]["swu"]).stat().st_size
    if outputs["tegraflash"].exists():
        img["tegraflash_source"] = str(outputs["tegraflash"].resolve())
    return sums


def _copy_with_checksum(src, dst):
    """Copy src to dst and return the sha256 of what was copied, in one pass: the files are big."""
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
