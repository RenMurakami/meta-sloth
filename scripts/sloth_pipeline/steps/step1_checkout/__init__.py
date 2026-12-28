"""Step 1: get a commit from GitHub, ready to build."""

from .ci_clone import checkout_files, find_commit
from .copy_secrets import copy_secrets
from .find_pushed_branch import find_pushed_branch
from .wait_for_quick_check import wait_for_quick_check

# The entries, in the order they are used.
__all__ = [
    "find_pushed_branch",    # which branch, if the user names none
    "find_commit",           # its newest commit on GitHub
    "wait_for_quick_check",  # after a push: go on only if GitHub's check has passed
    "checkout_files",        # CI: put the files of the commit into $SLOTH_CI_DIR
    "copy_secrets",          # CI: add the files that are not on GitHub
]
