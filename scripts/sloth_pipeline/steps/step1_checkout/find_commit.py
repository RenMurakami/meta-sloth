"""Which commit of GitHub to build."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.git.run_git import git, git_or_stop


def find_commit(ws, ci_dir, wanted):
    """The full hash of a commit or branch on GitHub.  Clones it into ci_dir first."""
    if not (ci_dir / ".git").exists():
        url = git(ws, "remote", "get-url", "origin")
        if not url:
            stop_with_error(f"{ws} has no remote 'origin'")
        git_or_stop("clone", "--quiet", "--no-checkout", url, str(ci_dir))
    git_or_stop("-C", str(ci_dir), "fetch", "--quiet", "--prune", "origin")
    commit = (git(ci_dir, "rev-parse", "--verify", "--quiet", f"origin/{wanted}^{{commit}}")
              or git(ci_dir, "rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}"))
    if not commit:
        stop_with_error(f"{wanted} is not on GitHub.  Push the workspace first")
    return commit
