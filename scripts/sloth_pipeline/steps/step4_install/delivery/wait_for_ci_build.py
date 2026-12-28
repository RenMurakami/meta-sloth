"""The build to deliver: waiting until CI has built the commit.

CD builds nothing: the board gets the very file that CI checked.
"""

import time

from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.archive.find_ci_build import find_ci_build
from sloth_pipeline.tools.archive.set_build_status import CHECKED, REJECTED

# How long a CI run may need to begin after a push.
_GRACE = 10


def wait_for_ci_build(cfg, commit):
    """build.json of the build of a workspace commit.  Stop if CI does not build it.

    Right after a push the CI run may not have begun yet, or it waits behind another
    one.  So the build is missing only if it is not there and nobody was building,
    twice in a row.
    """
    looked_before = False
    while True:
        lock = allow_only_one_run(cfg.ci_lock)
        nobody_builds = lock is not None
        with lock or allow_only_one_run(cfg.ci_lock,
                                        "sloth-pipeline: waiting for the CI run to finish ..."):
            build = _find_build_to_deliver(cfg.archive, cfg.need_ci_dir(), commit)
        if build:
            print(f"Build: {build['id']} passed CI")
            return build
        if nobody_builds and looked_before:
            stop_with_error(f"CI has not built workspace {commit[:7]}.  Push it to dev first")
        looked_before = nobody_builds
        time.sleep(_GRACE)


def _find_build_to_deliver(archive, ci_dir, commit):
    """build.json of the newest CI build of a commit, or None.  Stop if it did not pass."""
    build = find_ci_build(archive, ci_dir, commit)
    if not build:
        return None
    if build["status"] != CHECKED:
        stop_with_error(f"{build['id']} did not pass CI, so it is not delivered")
    if build["images"].get("prod", {}).get("status") == REJECTED:
        stop_with_error(f"{build['id']} failed on the board before, so it is not delivered again")
    return build
