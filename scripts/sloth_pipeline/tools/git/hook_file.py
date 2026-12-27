"""The hook file in .git.  It is not on GitHub: every clone installs its own."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.git.hook_text import read_branches_of_hook
from sloth_pipeline.tools.git.run_git import git


def find_hook_path(repo):
    path = git(repo, "rev-parse", "--git-path", "hooks/reference-transaction")
    if not path:
        stop_with_error(f"{repo} is not a git checkout")
    return repo / path


def read_installed_branches(path):
    """(branches that start CI, branches that start CD).  Stop if the hook is not ours."""
    if not path.exists():
        return [], []
    branches = read_branches_of_hook(path.read_text())
    if branches is None:
        stop_with_error(f"{path} exists and is not from sloth-pipeline; it was not changed")
    return branches


def write_hook_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Not on GitHub, but it may hold the board's address: only for this user.
    path.touch(mode=0o700)
    path.chmod(0o700)
    path.write_text(text)
