"""Every build in the archive."""

import json

from sloth_pipeline.tools.archive.add_build import STAGE_PREFIX
from sloth_pipeline.tools.archive.build_json import RECORD


def load_builds(archive):
    """build.json of every complete build, oldest first (IDs sort by time)."""
    builds = []
    for d in sorted(archive.iterdir()) if archive.is_dir() else []:
        # .incomplete-<ID>: a build still running or interrupted.
        if d.is_dir() and not d.name.startswith(".") and (d / RECORD).is_file():
            try:
                builds.append(json.loads((d / RECORD).read_text()))
            except ValueError:
                pass
    return builds


def find_incomplete_builds(archive):
    """IDs of builds that were interrupted or are still running."""
    return sorted(p.name[len(STAGE_PREFIX):] for p in archive.glob(STAGE_PREFIX + "*"))
