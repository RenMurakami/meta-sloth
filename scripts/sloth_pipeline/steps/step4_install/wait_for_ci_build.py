"""Waiting until CI has built a commit."""

import time

from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.steps.step4_install._find_build_to_deliver import find_build_to_deliver

# How long a CI run may need to begin after a push.
_GRACE = 10


def wait_for_ci_build(cfg, commit):
    """build.json of the build of a workspace commit.  Stop if CI does not build it.

    After a push of dev and main together, the CI run may not have begun yet, or it
    waits behind another one.  So the build is missing only if it is not there and
    nobody was building, twice in a row.
    """
    looked_before = False
    while True:
        lock = allow_only_one_run(cfg.ci_lock)
        nobody_builds = lock is not None
        with lock or allow_only_one_run(cfg.ci_lock,
                                        "sloth-pipeline: waiting for the CI run to finish ..."):
            build = find_build_to_deliver(cfg.archive, cfg.need_ci_dir(), commit)
        if build:
            print(f"Build: {build['id']} passed CI")
            return build
        if nobody_builds and looked_before:
            stop_with_error(f"CI has not built workspace {commit[:7]}.  Push it to dev first")
        looked_before = nobody_builds
        time.sleep(_GRACE)
