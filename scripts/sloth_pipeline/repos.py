"""Git state of the workspace repositories, recorded with every build."""

import subprocess
import tarfile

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
BUILD_INPUTS = ("meta-sloth", "tegra-demo-distro")


def git(repo, *args, binary=False):
    """Output of a git command in repo, or None if it fails."""
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                       text=not binary)
    if r.returncode != 0:
        return None
    return r.stdout if binary else r.stdout.strip()


def repo_state(path, untracked):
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


def workspace_states(ws):
    """repo_state() of every repository in REPOS that exists, by name."""
    states = {}
    for name, rel, untracked in REPOS:
        state = repo_state(ws / rel, untracked)
        if state:
            states[name] = state
    return states


def is_dirty(states):
    return any(states[n]["dirty"] for n in BUILD_INPUTS if n in states)


def save_dirty_state(name, path, untracked, dest):
    """Keep what is not committed, so a dirty build can be rebuilt exactly.

    Writes <name>.diff and <name>-untracked.tar into dest; returns their names.
    """
    saved = []
    diff = git(path, "diff", "HEAD", "--binary", binary=True)
    if diff:
        (dest / f"{name}.diff").write_bytes(diff)
        saved.append(f"{name}.diff")
    if untracked:
        files = (git(path, "ls-files", "--others", "--exclude-standard", "-z") or "")
        files = [f for f in files.split("\0") if f]
        if files:
            with tarfile.open(dest / f"{name}-untracked.tar", "w") as t:
                for f in files:
                    t.add(path / f, arcname=f)
            saved.append(f"{name}-untracked.tar")
    return saved


def save_all_dirty(ws, states, dest):
    """save_dirty_state() for every dirty repository; returns the file names."""
    saved = []
    for name, rel, untracked in REPOS:
        if states.get(name, {}).get("dirty"):
            saved += save_dirty_state(name, ws / rel, untracked, dest)
    return saved
