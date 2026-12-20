"""Command line: parse the arguments and run one subcommand."""

import argparse
import sys

from .commands import build, check, list_builds

COMMANDS = {"build": build.run, "check": check.run, "list": list_builds.run}


def parser():
    p = argparse.ArgumentParser(
        prog="sloth-pipeline",
        description="Build, check (Gate 1) and archive Sloth builds.",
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

    c = sub.add_parser("check", help="run Gate 1 again on an archived build")
    c.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")

    sub.add_parser("list", help="list archived builds")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    # Progress shows up at once, also when the output goes to a file or tee.
    sys.stdout.reconfigure(line_buffering=True)
    return COMMANDS[args.cmd](args)
