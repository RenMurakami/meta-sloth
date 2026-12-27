"""The clone of the workspace that `ci` builds in, and how git fills it."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.git.run_git import git, run_required_git


def find_commit(ws, ci_dir, wanted):
    """The full hash of a commit or branch on GitHub.  Clones it into ci_dir first."""
    if not (ci_dir / ".git").exists():
        url = git(ws, "remote", "get-url", "origin")
        if not url:
            stop_with_error(f"{ws} has no remote 'origin'")
        run_required_git("clone", "--quiet", "--no-checkout", url, str(ci_dir))
    run_required_git("-C", str(ci_dir), "fetch", "--quiet", "--prune", "origin")
    commit = (git(ci_dir, "rev-parse", "--verify", "--quiet", f"origin/{wanted}^{{commit}}")
              or git(ci_dir, "rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}"))
    if not commit:
        stop_with_error(f"{wanted} is not on GitHub.  Push the workspace first")
    return commit


def checkout_files(ci_dir, commit):
    """Put the files of the commit into ci_dir, with the submodules it records."""
    run_required_git("-C", str(ci_dir), "checkout", "--quiet", "--force", "--detach", commit)
    run_required_git("-C", str(ci_dir), "submodule", "--quiet", "sync")
    run_required_git("-C", str(ci_dir), "submodule", "--quiet", "update", "--init", "--force",
                     problem="Is the meta-sloth commit it records pushed?")
