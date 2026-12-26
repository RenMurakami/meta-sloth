"""Work that is not pushed."""

from sloth_pipeline.tools.git.run_git import git


def find_unpushed_work(ws, branch):
    """What GitHub does not have of the workspace's branch: a list of short texts."""
    missing = []
    changed = git(ws, "status", "--porcelain", "--untracked-files=no")
    if changed:
        names = [line.split(maxsplit=1)[1] for line in changed.splitlines()]
        missing.append(f"changes in {', '.join(names)} (not committed)")
    ahead = git(ws, "rev-list", "--count", f"origin/{branch}..HEAD")
    if ahead and ahead != "0":
        missing.append(f"{ahead} commit(s) (not pushed)")
    return missing
