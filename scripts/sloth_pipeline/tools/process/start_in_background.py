"""Starting a program that goes on after this one."""

import subprocess


def start_in_background(command, cwd, log):
    """Start a command apart from the terminal; return its process ID at once."""
    # Append: a run that waits for its turn must not damage the log of the one
    # before.  Nothing of ours stays open in it, or `git push` would not return.
    with open(log, "a") as out:
        return subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=out, start_new_session=True).pid
