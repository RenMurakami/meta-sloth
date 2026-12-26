"""The build to deliver.  CD builds nothing: the board gets the very file that CI checked."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.default_settings import CI_KAS_CONFIG
from sloth_pipeline.tools.archive.load_builds import load_builds
from sloth_pipeline.tools.archive.set_build_status import CHECKED, REJECTED
from sloth_pipeline.tools.git.run_git import git


def find_build_that_passed_ci(archive, ci_dir, commit):
    """build.json of the newest CI build of a workspace commit; stop if it did not pass.

    A merge commit has no build of its own.  A build of a commit with the same
    files is as good.
    """
    for build in reversed(load_builds(archive)):
        built = build["repos"].get("workspace", {}).get("commit")
        if build.get("kas_config") == CI_KAS_CONFIG and _have_same_files(ci_dir, built, commit):
            break
    else:
        stop_with_error(f"CI has not built workspace {commit[:7]}.  Push it to dev first")
    if build["status"] != CHECKED:
        stop_with_error(f"{build['id']} did not pass CI, so it is not delivered")
    if build["images"].get("prod", {}).get("status") == REJECTED:
        stop_with_error(f"{build['id']} failed on the board before, so it is not delivered again")
    print(f"Build: {build['id']} passed CI")
    return build


def _have_same_files(repo, commit, other):
    return commit == other or (
        bool(commit) and git(repo, "diff", "--quiet", commit, other) is not None)
