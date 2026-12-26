"""sloth-pipeline hook [BRANCH ...]: start CI by itself after a push of the workspace.

Git has no hook that runs after a push.  But a push that GitHub accepted moves
origin/<branch>, and Git tells the hook "reference-transaction" about that.  A
refused push, a commit or a local merge does not move origin/<branch>.

The hook file lies in .git and is not on GitHub: every clone installs its own.
"""

import os
import re
import shlex
import sys
from pathlib import Path

from ..common import die
from ..config import LAYER_DIR, Config
from ..repos import git

NAME = "reference-transaction"
MARK = 'Made by "sloth-pipeline hook'

HOOK = """#!/bin/sh
# {mark} {branches}"; run that again to change it.
# Git calls this whenever a branch has moved.
[ "$1" = committed ] || exit 0
while read -r old new ref; do
    case "$ref" in
    {refs}) ;;
    *) continue ;;
    esac
    # A fetch moves origin/<branch> too.  Work that came from somebody else is
    # on no local branch yet.
    [ -n "$(git branch --contains "$new" 2>/dev/null)" ] || continue
    (
        # Git's own variables would point the git commands of CI to this repository.
        unset $(git rev-parse --local-env-vars)
        # Settings of the shell that ran "sloth-pipeline hook": an editor that
        # pushes does not have them.
{settings}
        {command} ci "${{ref#refs/remotes/origin/}}" --background
    )
done
exit 0
"""


def run(args):
    cfg = Config()
    path = git(cfg.ws, "rev-parse", "--git-path", f"hooks/{NAME}")
    if not path:
        die(f"{cfg.ws} is not a git checkout")
    path = cfg.ws / path
    ours = path.is_file() and MARK in path.read_text()
    if path.exists() and not ours:
        die(f"{path} exists and is not from sloth-pipeline; it was not changed")

    if args.remove:
        if ours:
            path.unlink()
        print("sloth-pipeline: a push starts nothing on this PC")
        return 0
    if args.branches:
        _install(cfg, path, args.branches)
    elif not ours:
        print("sloth-pipeline: a push starts nothing on this PC.  "
              "Change that with:  sloth-pipeline hook <branch>")
        return 0
    branches = re.search(re.escape(MARK) + r' (.*)";', path.read_text())[1]
    print(f"sloth-pipeline: a push of the workspace to {' or '.join(branches.split())} starts CI")
    return 0


def _install(cfg, path, branches):
    for branch in branches:
        # Also keeps shell code out of the hook.
        if git(cfg.ws, "check-ref-format", "--branch", branch) is None \
                or not re.fullmatch(r"[\w./-]+", branch):
            die(f"{branch} is not a branch name")
    settings = {k: v for k, v in sorted(os.environ.items()) if k.startswith("SLOTH_")}
    path.parent.mkdir(parents=True, exist_ok=True)
    # Not on GitHub, but it may hold the board's address: only for this user.
    path.touch(mode=0o700)
    path.chmod(0o700)
    path.write_text(HOOK.format(
        mark=MARK, branches=" ".join(branches),
        refs="|".join(f"refs/remotes/origin/{b}" for b in branches),
        settings="\n".join(f"        export {k}={shlex.quote(v)}" for k, v in settings.items()),
        command=shlex.join([sys.executable, str(LAYER_DIR / "scripts" / "sloth-pipeline")])))
