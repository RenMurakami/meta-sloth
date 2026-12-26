"""Putting files on GitHub as a branch of their own."""

import os
import subprocess

# Not the address of a person: everyone can read the commit.
AUTHOR = ("-c", "user.name=sloth-pipeline", "-c", "user.email=sloth-pipeline@example.invalid")


def push_files_as_branch(directory, url, branch, title):
    """Make the files in directory the only commit of a branch.  False if that failed."""
    for args in (("init", "--quiet"), ("add", "--all", "--force"),
                 (*AUTHOR, "commit", "--quiet", "--message", title),
                 ("push", "--quiet", "--force", url, f"HEAD:refs/heads/{branch}")):
        if subprocess.run(["git", "-C", str(directory), *args], stdin=subprocess.DEVNULL,
                          env=dict(os.environ, GIT_TERMINAL_PROMPT="0")).returncode:
            return False
    return True
