"""The build archive: one directory per build, $SLOTH_ARCHIVE/<ID>/.

A build is staged in .incomplete-<ID>/ and renamed to <ID>/ when it ends
(passed or failed), so a directory without the dot is always complete.
build.json in it is the record of the build; its "format" is ARCHIVE_FORMAT.
"""

import json
import os

from .config import IMAGES

# Bump when build.json changes in a way older readers would misread.
ARCHIVE_FORMAT = 1

STAGE_PREFIX = ".incomplete-"


def load_builds(archive):
    """build.json of every complete build, oldest first (IDs sort by time)."""
    builds = []
    for d in sorted(archive.iterdir()) if archive.is_dir() else []:
        bj = d / "build.json"
        # .incomplete-<ID>: a build still running or interrupted.
        if d.is_dir() and not d.name.startswith(".") and bj.is_file():
            try:
                builds.append(json.loads(bj.read_text()))
            except ValueError:
                pass
    return builds


def incomplete_builds(archive):
    """IDs of builds that were interrupted or are still running."""
    return sorted(p.name[len(STAGE_PREFIX):] for p in archive.glob(STAGE_PREFIX + "*"))


def previous_size(archive, kind, before_id):
    """(swu size, build ID) of the newest earlier build that has this image."""
    for b in reversed(load_builds(archive)):
        if b["id"] >= before_id:
            continue
        img = b.get("images", {}).get(kind)
        if img and img.get("swu_size"):
            return (img["swu_size"], b["id"])
    return None


def new_build_id(archive, started, meta_sloth_short, dirty):
    """YYYYMMDD-HHMM-<meta-sloth commit>[-dirty], with .2, .3 ... if taken."""
    base_id = f"{started:%Y%m%d-%H%M}-{meta_sloth_short}" + ("-dirty" if dirty else "")
    build_id = base_id
    n = 2
    while (archive / build_id).exists():
        build_id = f"{base_id}.{n}"
        n += 1
    return build_id


def save_board_log(archive, build_id, image, text):
    """Write board-log-<kind>.txt of a build; None if it is not archived."""
    kind = next((k for k, name in IMAGES.items() if name == image), None)
    if kind is None or not (archive / build_id / "build.json").is_file():
        return None
    path = archive / build_id / f"board-log-{kind}.txt"
    path.write_text(text)
    return path


def stage_dir(archive, build_id):
    """Create and return the staging directory of a new build."""
    stage = archive / f"{STAGE_PREFIX}{build_id}"
    stage.mkdir()
    return stage


def publish(stage, archive, build_id):
    """Turn a staging directory into the finished build directory."""
    final = archive / build_id
    os.rename(stage, final)
    return final
