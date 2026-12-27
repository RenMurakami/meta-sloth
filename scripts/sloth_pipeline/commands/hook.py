"""sloth-pipeline hook [BRANCH ...] [--cd BRANCH ...]: a push of the workspace starts CI or CD.

tools/git/hook_text.py says how that works.
"""

import os
import re
import sys

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.program_paths import PROGRAM
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.tools.git.hook_file import (
    find_hook_path, read_installed_branches, write_hook_file)
from sloth_pipeline.tools.git.hook_text import make_hook_text
from sloth_pipeline.tools.git.run_git import git


def _add_hook_arguments(parser):
    parser.add_argument("branches", nargs="*", metavar="branch",
                        help="the branches that start CI (default: show the present setting)")
    parser.add_argument("--cd", nargs="+", default=[], metavar="branch",
                        help="the branches that start CD")
    parser.add_argument("--remove", action="store_true", help="a push starts nothing any more")


@define_command("hook", "start CI or CD by itself after a push of the workspace",
                arguments=_add_hook_arguments)
def hook_command(args):
    cfg = Settings()
    path = find_hook_path(cfg.ws)
    ci_branches, cd_branches = read_installed_branches(path)
    if args.remove:
        path.unlink(missing_ok=True)
        print("sloth-pipeline: a push starts nothing on this PC")
        return 0
    if args.branches or args.cd:
        ci_branches, cd_branches = args.branches, args.cd
        _check_names(cfg.ws, ci_branches + cd_branches)
        if cd_branches:
            cfg.need_board()  # the hook stores the settings of now
        settings = {k: v for k, v in sorted(os.environ.items()) if k.startswith("SLOTH_")}
        write_hook_file(path, make_hook_text(ci_branches, cd_branches, settings,
                                             [sys.executable, str(PROGRAM)]))
    if not ci_branches + cd_branches:
        print("sloth-pipeline: a push starts nothing on this PC.  "
              "Change that with:  sloth-pipeline hook <branch> --cd <branch>")
    for name, branches in (("CI", ci_branches), ("CD", cd_branches)):
        if branches:
            print(f"sloth-pipeline: a push of the workspace to {' or '.join(branches)} "
                  f"starts {name}")
    return 0


def _check_names(ws, branches):
    """Stop if one is no branch name or is there twice.  Also keeps shell code out of the hook."""
    for branch in branches:
        if git(ws, "check-ref-format", "--branch", branch) is None \
                or not re.fullmatch(r"[\w./-]+", branch):
            stop_with_error(f"{branch} is not a branch name")
    if len(set(branches)) < len(branches):
        stop_with_error("a branch starts either CI or CD, not both")
