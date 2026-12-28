"""Finding the CI build of a commit."""

from sloth_pipeline.config.default_settings import CI_KAS_CONFIG
from sloth_pipeline.tools.archive.load_builds import load_builds
from sloth_pipeline.tools.git.run_git import git


def find_ci_build(archive, repo, commit, ignore=()):
    """build.json of the newest CI build with the files of a workspace commit, or None.

    A merge commit may have no build of its own.  A build of a commit with the same
    files is as good.  repo: a clone that has the commits.  ignore: IDs of builds
    that do not count.
    """
    for build in reversed(load_builds(archive)):
        built = build["repos"].get("workspace", {}).get("commit")
        if (build.get("kas_config") == CI_KAS_CONFIG and build["id"] not in ignore
                and _has_same_files(repo, built, commit)):
            return build
    return None


def _has_same_files(repo, commit, other):
    return commit == other or (
        bool(commit) and git(repo, "diff", "--quiet", commit, other) is not None)
