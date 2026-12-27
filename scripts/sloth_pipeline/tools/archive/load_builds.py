"""Every build in the archive."""

import contextlib

from sloth_pipeline.tools.archive.add_build import STAGE_PREFIX
from sloth_pipeline.tools.archive.build_json import find_build_json


def load_builds(archive):
    """build.json of every complete build, oldest first (IDs sort by time)."""
    builds = []
    for d in sorted(archive.iterdir()) if archive.is_dir() else []:
        # .incomplete-<ID>: a build still running or interrupted.
        if not d.name.startswith("."):
            with contextlib.suppress(ValueError):  # a file that is damaged
                builds.append(find_build_json(archive, d.name))
    return [build for build in builds if build is not None]


def find_incomplete_builds(archive):
    """IDs of builds that were interrupted or are still running."""
    return sorted(p.name[len(STAGE_PREFIX):] for p in archive.glob(STAGE_PREFIX + "*"))
