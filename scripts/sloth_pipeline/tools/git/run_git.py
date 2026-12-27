"""Running Git."""

import os
import subprocess

from sloth_pipeline.common.stop_with_error import stop_with_error


def git(repo, *args, binary=False):
    """Output of a git command in repo, or None if it fails."""
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                       text=not binary)
    if r.returncode != 0:
        return None
    return r.stdout if binary else r.stdout.strip()


def run_required_git(*args, problem=""):
    """Run git; stop with its message if it fails.  Never ask for a password."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if subprocess.run(["git", *args], env=env, stdin=subprocess.DEVNULL).returncode:
        command = next(a for a in args if a in ("clone", "fetch", "checkout", "submodule"))
        stop_with_error(f"git {command} failed.  {problem}".rstrip())
