"""The text of the Git hook that starts CI or CD after a push.

Git has no hook that runs after a push.  But a push that GitHub accepted moves
origin/<branch>, and Git tells the hook "reference-transaction" about that.  A
refused push, a commit or a local merge does not move origin/<branch>.
"""

import re
import shlex

MARK = 'Made by "sloth-pipeline hook'

HOOK = """#!/bin/sh
# {mark} {arguments}"; run that again to change it.
# Git calls this whenever a branch has moved.
[ "$1" = committed ] || exit 0
while read -r old new ref; do
    case "$ref" in
{cases}
    *) continue ;;
    esac
    # A fetch moves origin/<branch> too.  Work that came from somebody else is
    # on no local branch yet.
    [ -n "$(git branch --contains "$new" 2>/dev/null)" ] || continue
    (
        # Git's own variables would point our git commands to this repository.
        unset $(git rev-parse --local-env-vars)
        # Settings of the shell that ran "sloth-pipeline hook": an editor that
        # pushes does not have them.
{settings}
        {command} "$run" "${{ref#refs/remotes/origin/}}" --background
    )
done
exit 0
"""


def make_hook_text(ci_branches, cd_branches, settings, command):
    """The hook file.  settings: {variable: value}; command: the words before "ci" or "cd"."""
    cases = [f"    {'|'.join(f'refs/remotes/origin/{b}' for b in branches)}) run={run} ;;"
             for run, branches in (("ci", ci_branches), ("cd", cd_branches)) if branches]
    return HOOK.format(
        mark=MARK, cases="\n".join(cases),
        arguments=" ".join(ci_branches + (["--cd", *cd_branches] if cd_branches else [])),
        settings="\n".join(f"        export {k}={shlex.quote(v)}" for k, v in settings.items()),
        command=shlex.join(command))


def read_branches_of_hook(text):
    """(branches that start CI, branches that start CD); None if the hook is not ours."""
    found = re.search(re.escape(MARK) + r' (.*)";', text)
    if not found:
        return None
    ci_branches, _, cd_branches = found[1].partition("--cd")
    return ci_branches.split(), cd_branches.split()
