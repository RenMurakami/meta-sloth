"""Step 1: get a commit from GitHub, ready to build."""

from .ci_clone import checkout_files, find_commit
from .copy_secrets import copy_secrets
from .find_pushed_branch import find_pushed_branch

# The entries, in the order they are used.
__all__ = [
    "find_pushed_branch",  # which branch, if the user names none
    "find_commit",         # its newest commit on GitHub
    "checkout_files",      # `ci`: put the files of the commit into $SLOTH_CI_DIR
    "copy_secrets",        # `ci`: add the files that are not on GitHub
]
