"""Command line: parse the arguments and run one subcommand."""

import argparse
import sys

from .commands import (build, check, ci, deploy, gate2, gate4, hook, list_builds, report,
                       rollback)

COMMANDS = {
    "build": build.run,
    "check": check.run,
    "ci": ci.run,
    "report": report.run,
    "hook": hook.run,
    "deploy": deploy.run,
    "gate2": gate2.run,
    "gate4": gate4.run,
    "rollback": rollback.run,
    "list": list_builds.run,
}


def parser():
    p = argparse.ArgumentParser(
        prog="sloth-pipeline",
        description="Build, check, archive and deploy Sloth builds.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Settings come from the environment (SLOTH_ARCHIVE is required).\n"
               "Full instructions: meta-sloth/scripts/README.md")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="build, run Gate 1 and archive")
    b.add_argument("--image", choices=("both", "prod", "dev"), default="both",
                   help="which image(s) to build (default: both)")
    b.add_argument("--tegraflash", action="store_true",
                   help="also archive the tegraflash bundle (2.5 GB per image), "
                        "for a release or a full reflash")

    i = sub.add_parser("ci", help="build a commit that is on GitHub, in a directory of its own")
    i.add_argument("commit", nargs="?",
                   help="commit or branch of the workspace (default: the current branch)")
    i.add_argument("--background", action="store_true",
                   help="return at once and build in the background, with --once")
    i.add_argument("--once", action="store_true",
                   help="do nothing if CI has built that commit already")
    i.add_argument("--log", help=argparse.SUPPRESS)  # where --background sends the output

    r = sub.add_parser("report", help="show the result of an archived build on GitHub Actions")
    r.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")
    r.add_argument("--preview", metavar="DIR",
                   help="send nothing; write what would be sent into the new directory DIR")

    h = sub.add_parser("hook", help="start CI by itself after a push of the workspace")
    h.add_argument("branches", nargs="*", metavar="branch",
                   help="the branches that start it (default: show the present setting)")
    h.add_argument("--remove", action="store_true", help="a push starts nothing any more")

    c = sub.add_parser("check", help="run Gate 1 again on an archived build")
    c.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")

    d = sub.add_parser("deploy", help="install an archived build on the board, then run Gates 2 and 4")
    d.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")
    d.add_argument("--image", choices=("prod", "dev"), default="prod",
                   help="which image to install (default: prod)")

    g = sub.add_parser("gate2", help="check the build that runs on the board now")
    g.add_argument("id", nargs="?", help="fail unless the board runs this build")

    sub.add_parser("gate4", help="reboot the board and check it again")

    sub.add_parser("rollback", help="save the board's log and go back to the other slot")

    sub.add_parser("list", help="list archived builds")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    # Progress shows up at once, also when the output goes to a file or tee.
    sys.stdout.reconfigure(line_buffering=True)
    return COMMANDS[args.cmd](args)
