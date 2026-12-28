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


def read_git_password(repo, url):
    """The stored password that `git push` uses for url, or None.  Never print it."""
    # Ask nobody for it, neither in the terminal nor in a window of an editor.
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="")
    r = subprocess.run(["git", "-C", str(repo), "credential", "fill"], env=env,
                       input=f"url={url}\n\n", capture_output=True, text=True)
    answer = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    return answer.get("password") or None


def _run_git_unattended(*args):
    """Run git, its messages on the screen, never asking for a password.  True if it worked."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", *args], env=env, stdin=subprocess.DEVNULL).returncode == 0


def run_required_git(*args, problem=""):
    """_run_git_unattended() for what has to work: stop if it fails."""
    if not _run_git_unattended(*args):
        command = next(a for a in args if a in ("clone", "fetch", "checkout", "submodule"))
        stop_with_error(f"git {command} failed.  {problem}".rstrip())
