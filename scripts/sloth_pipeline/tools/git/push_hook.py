"""The Git hook that starts CI or CD after a push.

Git has no hook that runs after a push.  But a push that GitHub accepted moves
origin/<branch>, and Git tells the hook "reference-transaction" about that.  A
refused push, a commit or a local merge does not move origin/<branch>.

Only this file knows what the hook is and where it lies.  The hook is not on
GitHub: every clone installs its own.
"""

import re
import shlex

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.git.run_git import git

_MARK = 'Made by "sloth-pipeline hook'

_HOOK = """#!/bin/sh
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


def read_installed_branches(repo):
    """(branches that start CI, branches that start CD).  Stop if the hook is not ours."""
    path = _find_hook_path(repo)
    if not path.exists():
        return [], []
    branches = _read_branches_of_hook(path.read_text())
    if branches is None:
        stop_with_error(f"{path} exists and is not from sloth-pipeline; it was not changed")
    return branches


def install_hook(repo, ci_branches, cd_branches, settings, command):
    """From now on a push of these branches starts CI or CD.

    settings: {variable: value}; command: the words before "ci" or "cd".
    """
    _check_branch_names(repo, ci_branches + cd_branches)
    read_installed_branches(repo)  # stops if the hook is not ours
    path = _find_hook_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Not on GitHub, but it may hold the board's address: only for this user.
    path.touch(mode=0o700)
    path.chmod(0o700)
    path.write_text(_make_hook_text(ci_branches, cd_branches, settings, command))


def remove_hook(repo):
    """From now on a push starts nothing."""
    read_installed_branches(repo)  # stops if the hook is not ours
    _find_hook_path(repo).unlink(missing_ok=True)


def _find_hook_path(repo):
    path = git(repo, "rev-parse", "--git-path", "hooks/reference-transaction")
    if not path:
        stop_with_error(f"{repo} is not a git checkout")
    return repo / path


def _check_branch_names(repo, branches):
    """Stop if one is no branch name.  This also keeps shell code out of the hook."""
    for branch in branches:
        if git(repo, "check-ref-format", "--branch", branch) is None \
                or not re.fullmatch(r"[\w./-]+", branch):
            stop_with_error(f"{branch} is not a branch name")


def _make_hook_text(ci_branches, cd_branches, settings, command):
    """The hook file.  settings: {variable: value}; command: the words before "ci" or "cd"."""
    cases = [f"    {'|'.join(f'refs/remotes/origin/{b}' for b in branches)}) run={run} ;;"
             for run, branches in (("ci", ci_branches), ("cd", cd_branches)) if branches]
    return _HOOK.format(
        mark=_MARK, cases="\n".join(cases),
        arguments=" ".join(ci_branches + (["--cd", *cd_branches] if cd_branches else [])),
        settings="\n".join(f"        export {k}={shlex.quote(v)}" for k, v in settings.items()),
        command=shlex.join(command))


def _read_branches_of_hook(text):
    """(branches that start CI, branches that start CD); None if the hook is not ours."""
    found = re.search(re.escape(_MARK) + r' (.*)";', text)
    if not found:
        return None
    ci_branches, _, cd_branches = found[1].partition("--cd")
    return ci_branches.split(), cd_branches.split()
