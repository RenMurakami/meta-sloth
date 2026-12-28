"""sloth-pipeline hook [BRANCH ...] [--cd BRANCH ...]: a push of the workspace starts CI or CD.

tools/git/push_hook.py says how that works.
"""

import os
import sys

from sloth_pipeline.commands._define_command import define_command
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.program_paths import PROGRAM
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.tools.git.push_hook import install_hook, read_installed_branches, remove_hook


def _add_hook_arguments(parser):
    parser.add_argument("branches", nargs="*", metavar="branch",
                        help="the branches that start CI (default: show the present setting)")
    parser.add_argument("--cd", nargs="+", default=[], metavar="branch",
                        help="the branches that start CI, then CD")
    parser.add_argument("--remove", action="store_true", help="a push starts nothing any more")


@define_command("hook", "start CI or CD by itself after a push of the workspace",
                arguments=_add_hook_arguments)
def hook_command(args):
    cfg = Settings()
    ci_branches, cd_branches = read_installed_branches(cfg.ws)
    if args.remove:
        remove_hook(cfg.ws)
        print("sloth-pipeline: a push starts nothing on this PC")
        return 0
    if args.branches or args.cd:
        ci_branches, cd_branches = args.branches, args.cd
        if len(set(ci_branches + cd_branches)) < len(ci_branches + cd_branches):
            stop_with_error("a branch starts either CI or CD, not both")
        if cd_branches:
            cfg.need_board()  # the hook stores the settings of now
        settings = {k: v for k, v in sorted(os.environ.items()) if k.startswith("SLOTH_")}
        install_hook(cfg.ws, ci_branches, cd_branches, settings,
                     [sys.executable, str(PROGRAM)])
    if not ci_branches + cd_branches:
        print("sloth-pipeline: a push starts nothing on this PC.  "
              "Change that with:  sloth-pipeline hook <branch> --cd <branch>")
    for name, branches in (("CI", ci_branches), ("CI, then CD", cd_branches)):
        if branches:
            print(f"sloth-pipeline: a push of the workspace to {' or '.join(branches)} "
                  f"starts {name}")
    return 0
