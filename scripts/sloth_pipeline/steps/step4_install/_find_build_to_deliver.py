"""The build to deliver.  CD builds nothing: the board gets the very file that CI checked."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.archive.find_ci_build import find_ci_build
from sloth_pipeline.tools.archive.set_build_status import CHECKED, REJECTED


def find_build_to_deliver(archive, ci_dir, commit):
    """build.json of the newest CI build of a commit, or None.  Stop if it did not pass."""
    build = find_ci_build(archive, ci_dir, commit)
    if not build:
        return None
    if build["status"] != CHECKED:
        stop_with_error(f"{build['id']} did not pass CI, so it is not delivered")
    if build["images"].get("prod", {}).get("status") == REJECTED:
        stop_with_error(f"{build['id']} failed on the board before, so it is not delivered again")
    return build
