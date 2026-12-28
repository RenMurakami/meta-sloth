"""Which commit is meant by a branch or a hash, and what GitHub has."""

from sloth_pipeline.tools.git.run_git import git


def read_pushed_commit(ws, wanted):
    """The full hash of a branch on GitHub, or of a commit.  None if there is none.

    It asks GitHub.  origin/<branch> on this PC is older after a merge on GitHub.
    """
    answer = git(ws, "ls-remote", "origin", f"refs/heads/{wanted}")
    return answer.split()[0] if answer else resolve_commit(ws, wanted)


def resolve_commit(repo, wanted):
    """The same from what the repository has got from GitHub so far."""
    for name in (f"origin/{wanted}", wanted):
        commit = git(repo, "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}")
        if commit:
            return commit
    return None
