"""The commit of every repository in the workspace, recorded with a build."""

from sloth_pipeline.tools.git.run_git import git

# (name in build.json, path in the workspace, count untracked files as dirty)
REPOS = (
    ("meta-sloth", "meta-sloth", True),
    ("yocto-jetson-buildenv", "yocto-jetson-buildenv", True),
    ("tegra-demo-distro", "tegra-demo-distro", False),
    ("workspace", ".", False),
)

# Uncommitted changes in these repos change what is built, so they make the
# build ID "-dirty".  (The workspace only records submodule pointers, and the
# buildenv only the container.)
_BUILD_INPUTS = ("meta-sloth", "tegra-demo-distro")


def read_workspace_states(ws):
    """_read_repo_state() of every repository in REPOS that exists, by name."""
    states = {}
    for name, rel, untracked in REPOS:
        state = _read_repo_state(ws / rel, untracked)
        if state:
            states[name] = state
    return states


def has_uncommitted_changes(states):
    return any(states[n]["dirty"] for n in _BUILD_INPUTS if n in states)


def _read_repo_state(path, untracked):
    """{commit, short, branch, dirty} of one repository, or None if it is not one."""
    if git(path, "rev-parse", "--git-dir") is None:
        return None
    status = git(path, "status", "--porcelain",
                 "--untracked-files=" + ("normal" if untracked else "no"))
    commit = git(path, "rev-parse", "HEAD") or ""
    return {
        "commit": commit,
        "short": commit[:7],
        "branch": git(path, "rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": bool(status),
    }
