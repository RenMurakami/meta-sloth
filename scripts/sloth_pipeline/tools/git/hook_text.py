"""The text of the Git hook that starts CI after a push.

Git has no hook that runs after a push.  But a push that GitHub accepted moves
origin/<branch>, and Git tells the hook "reference-transaction" about that.  A
refused push, a commit or a local merge does not move origin/<branch>.
"""

import re
import shlex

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


def make_hook_text(branches, settings, command):
    """The hook file.  settings: {variable: value}; command: the words before "ci"."""
    return HOOK.format(
        mark=MARK, branches=" ".join(branches),
        refs="|".join(f"refs/remotes/origin/{b}" for b in branches),
        settings="\n".join(f"        export {k}={shlex.quote(v)}" for k, v in settings.items()),
        command=shlex.join(command))


def read_branches_of_hook(text):
    """The branches a hook file is for, or None if hook_text() did not make it."""
    found = re.search(re.escape(MARK) + r' (.*)";', text)
    return found[1].split() if found else None
