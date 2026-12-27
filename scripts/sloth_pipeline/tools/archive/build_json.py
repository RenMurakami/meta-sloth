"""build.json of one build: read it, write it."""

import json
import os

from sloth_pipeline.common.stop_with_error import stop_with_error

# Bump when build.json changes in a way older readers would misread.
ARCHIVE_FORMAT = 1
_RECORD = "build.json"


def find_build_json(archive, build_id):
    """build.json of one build, or None if it is not in the archive."""
    path = archive / build_id / _RECORD
    return json.loads(path.read_text()) if path.is_file() else None


def load_build_json(archive, build_id):
    """find_build_json() for a build that has to be there: stop if it is not."""
    record = find_build_json(archive, build_id)
    if record is None:
        stop_with_error(f"no build {build_id} in {archive}")
    return record


def save_build_json(directory, record):
    """Write build.json through a temporary file, so a crash never leaves half a file."""
    path = directory / _RECORD
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n")
    os.replace(tmp, path)
