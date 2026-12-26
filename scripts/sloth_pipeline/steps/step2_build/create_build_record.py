"""The start of a build: its ID, its directory and its build.json."""

import datetime

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.archive import build_json
from sloth_pipeline.tools.archive.add_build import make_build_id, make_staging_dir
from sloth_pipeline.tools.container.read_container_image_id import read_container_image_id
from sloth_pipeline.tools.git.read_repo_states import has_uncommitted_changes, read_workspace_states
from sloth_pipeline.tools.git.save_uncommitted_changes import save_uncommitted_changes


def create_build_record(cfg):
    """Give the build an ID and a staging directory.  Returns (build.json, the directory)."""
    states = read_workspace_states(cfg.ws)
    if "meta-sloth" not in states:
        stop_with_error(f"{cfg.ws}/meta-sloth is not a git checkout")
    started = datetime.datetime.now()
    build_id = make_build_id(cfg.archive, started, states["meta-sloth"]["short"],
                             has_uncommitted_changes(states))
    stage = make_staging_dir(cfg.archive, build_id)
    build = {
        "format": build_json.ARCHIVE_FORMAT,
        "id": build_id,
        "status": "building",
        "started": started.isoformat(timespec="seconds"),
        "machine": cfg.machine,
        "kas_config": cfg.kas_config,
        "docker_image": {"name": cfg.docker_image, "id": read_container_image_id(cfg)},
        "repos": states,
        "dirty_state_files": save_uncommitted_changes(cfg.ws, states, stage),
        "images": {},
    }
    build_json.save_build_json(stage, build)
    return build, stage
