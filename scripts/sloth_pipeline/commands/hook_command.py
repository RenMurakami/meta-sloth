"""sloth-pipeline hook [BRANCH ...]: start CI by itself after a push of the workspace.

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


def add_hook_arguments(parser):
    parser.add_argument("branches", nargs="*", metavar="branch",
                        help="the branches that start it (default: show the present setting)")
    parser.add_argument("--remove", action="store_true", help="a push starts nothing any more")


@define_command("hook", "start CI by itself after a push of the workspace",
                arguments=add_hook_arguments)
def hook_command(args):
    cfg = Settings()
    path = find_hook_path(cfg.ws)
    branches = read_installed_branches(path)
    if args.remove:
        path.unlink(missing_ok=True)
        print("sloth-pipeline: a push starts nothing on this PC")
        return 0
    if args.branches:
        branches = args.branches
        _check_names(cfg.ws, branches)
        settings = {k: v for k, v in sorted(os.environ.items()) if k.startswith("SLOTH_")}
        write_hook_file(path, make_hook_text(branches, settings, [sys.executable, str(PROGRAM)]))
    if not branches:
        print("sloth-pipeline: a push starts nothing on this PC.  "
              "Change that with:  sloth-pipeline hook <branch>")
        return 0
    print(f"sloth-pipeline: a push of the workspace to {' or '.join(branches)} starts CI")
    return 0


def _check_names(ws, branches):
    """Stop if one is no branch name.  This also keeps shell code out of the hook."""
    for branch in branches:
        if git(ws, "check-ref-format", "--branch", branch) is None \
                or not re.fullmatch(r"[\w./-]+", branch):
            stop_with_error(f"{branch} is not a branch name")
