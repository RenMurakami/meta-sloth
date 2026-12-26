"""The files of a build that the archive keeps."""

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.steps.step2_build.copy_and_hash import copy_and_hash

# The rootfs tarball is inside the .swu; the tegraflash bundle (2.5 GB) only
# with --tegraflash.
ARCHIVED = ("swu", "manifest", "spdx", "testdata")


def save_build_outputs(outputs, stage, img, tegraflash):
    """Copy the outputs of one image into the stage directory and note them in img.

    outputs: from build_output_paths(); img: the image in build.json.  Returns the
    lines for SHA256SUMS.
    """
    sums = []
    img["files"] = {}
    for key in ARCHIVED + (("tegraflash",) if tegraflash else ()):
        if not outputs[key].exists():
            continue
        dst = stage / outputs[key].name
        size = bytes_to_readable(outputs[key].stat().st_size)
        print(f"  archiving {dst.name} ({size})", flush=True)
        sums.append(f"{copy_and_hash(outputs[key], dst)}  {dst.name}")
        img["files"][key] = dst.name
    if "swu" in img["files"]:
        img["swu_size"] = (stage / img["files"]["swu"]).stat().st_size
    if outputs["tegraflash"].exists():
        img["tegraflash_source"] = str(outputs["tegraflash"].resolve())
    return sums
