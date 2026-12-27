"""Command line: parse the arguments and run one subcommand."""

import argparse
import sys

from sloth_pipeline.commands import COMMANDS


def main(argv=None):
    args = _make_parser().parse_args(argv)
    # Progress shows up at once, also when the output goes to a file or tee.
    sys.stdout.reconfigure(line_buffering=True)
    return args.run_command(args)


def _make_parser():
    p = argparse.ArgumentParser(
        prog="sloth-pipeline",
        description="Build, check, archive and deploy Sloth builds.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Settings come from the environment (SLOTH_ARCHIVE is required).\n"
               "Full instructions: meta-sloth/scripts/README.md")
    sub = p.add_subparsers(dest="cmd", required=True)
    for command in COMMANDS:
        c = sub.add_parser(command.command_name, help=command.help_line)
        command.add_arguments(c)
        c.set_defaults(run_command=command)
    return p
