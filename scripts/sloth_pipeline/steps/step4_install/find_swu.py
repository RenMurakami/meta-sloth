"""The .swu to install."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.tools.archive.build_json import load_build_json
from sloth_pipeline.tools.archive.set_build_status import FAILED


def find_swu(archive_dir, build_id, kind):
    """(path of the .swu, machine) of a build that passed Gate 1."""
    build = load_build_json(archive_dir, build_id)
    img = build.get("images", {}).get(kind)
    if not img:
        stop_with_error(f"{build_id} has no {IMAGES[kind]}")
    if img["status"] == FAILED:
        stop_with_error(f"{IMAGES[kind]} of {build_id} failed Gate 1; "
                        "it is not installed on a board")
    swu = archive_dir / build_id / img.get("files", {}).get("swu", "missing.swu")
    if not swu.is_file():
        stop_with_error(f"{swu} not found")
    return swu, build["machine"]
