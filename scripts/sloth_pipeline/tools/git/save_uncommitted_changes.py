"""Keeping what is not committed, with the build that contains it."""

import tarfile

from sloth_pipeline.tools.git.read_repo_states import REPOS
from sloth_pipeline.tools.git.run_git import git


def save_uncommitted_changes(ws, states, dest):
    """_save_changes_of_repo() for every dirty repository; returns the file names."""
    saved = []
    for name, rel, untracked in REPOS:
        if states.get(name, {}).get("dirty"):
            saved += _save_changes_of_repo(name, ws / rel, untracked, dest)
    return saved


def _save_changes_of_repo(name, path, untracked, dest):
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
