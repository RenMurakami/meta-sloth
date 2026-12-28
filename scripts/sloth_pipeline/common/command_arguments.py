"""Arguments that several commands have."""

import argparse


def add_build_id_argument(parser):
    parser.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")


def add_commit_arguments(parser, background):
    """For a command that works on a pushed commit.  background: the help of --background."""
    parser.add_argument("commit", nargs="?",
                        help="commit or branch of the workspace (default: the current branch)")
    parser.add_argument("--background", action="store_true", help=background)
    # What --background adds: where the output goes, and to keep the order of a push.
    parser.add_argument("--log", help=argparse.SUPPRESS)
    parser.add_argument("--after-push", action="store_true", help=argparse.SUPPRESS)
