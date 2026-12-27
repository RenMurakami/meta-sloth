"""Arguments that several commands have."""

import argparse


def add_build_id_argument(parser):
    parser.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")


def add_commit_arguments(parser, background):
    """For a command that works on a pushed commit.  background: the help of --background."""
    parser.add_argument("commit", nargs="?",
                        help="commit or branch of the workspace (default: the current branch)")
    parser.add_argument("--background", action="store_true", help=background)
    # Where --background sends the output.
    parser.add_argument("--log", help=argparse.SUPPRESS)
