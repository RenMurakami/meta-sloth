"""Adding a build to the archive.

It is staged in .incomplete-<ID>/ and renamed to <ID>/ when it ends (passed or
failed), so a directory without the dot is always complete.
"""

import datetime
import os

from sloth_pipeline.tools.archive.build_json import save_build_json

STAGE_PREFIX = ".incomplete-"


def make_build_id(archive, started, meta_sloth_short, dirty):
    """YYYYMMDD-HHMM-<meta-sloth commit>[-dirty], with .2, .3 ... if taken."""
    base_id = f"{started:%Y%m%d-%H%M}-{meta_sloth_short}" + ("-dirty" if dirty else "")
    build_id = base_id
    n = 2
    while (archive / build_id).exists():
        build_id = f"{base_id}.{n}"
        n += 1
    return build_id


def make_staging_dir(archive, build_id):
    """Create and return the staging directory of a new build."""
    stage = archive / f"{STAGE_PREFIX}{build_id}"
    stage.mkdir()
    return stage


def move_into_archive(stage, archive, build):
    """Turn a staging directory into the finished build directory."""
    build["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    save_build_json(stage, build)
    os.rename(stage, archive / build["id"])
