"""sloth-pipeline ci [COMMIT]: build what was pushed, apart from the work in progress.

COMMIT is a commit or a branch of the workspace repository on GitHub.  It is
checked out in its own directory ($SLOTH_CI_DIR), with the meta-sloth commit it
records and every other layer at its pinned commit.  The `sloth-pipeline build`
of that commit then builds there and puts the result into the usual archive.
The logs, without private values, go to GitHub Actions (steps/step8_report/).

The Git hook (hook_command.py) calls it with --background after a push.
"""

import argparse
import datetime
import os
import sys

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.config.default_settings import CI_KAS_CONFIG
from sloth_pipeline.config.program_paths import PROGRAM
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout.checkout_files import checkout_files
from sloth_pipeline.steps.step1_checkout.copy_secrets import copy_secrets
from sloth_pipeline.steps.step1_checkout.find_commit import find_commit
from sloth_pipeline.steps.step1_checkout.find_pushed_branch import find_pushed_branch
from sloth_pipeline.steps.step2_build.build_checked_out_commit import build_checked_out_commit
from sloth_pipeline.steps.step8_report.report_ci_result import report_ci_result
from sloth_pipeline.tools.archive.find_newest_build import find_newest_build
from sloth_pipeline.tools.git.run_git import git
from sloth_pipeline.tools.github.actions_page_url import actions_page_url
from sloth_pipeline.tools.process.start_in_background import start_in_background


def add_ci_arguments(parser):
    parser.add_argument("commit", nargs="?",
                        help="commit or branch of the workspace (default: the current branch)")
    parser.add_argument("--background", action="store_true",
                        help="return at once and build in the background, with --once")
    parser.add_argument("--once", action="store_true",
                        help="do nothing if CI has built that commit already")
    # Where --background sends the output.
    parser.add_argument("--log", help=argparse.SUPPRESS)


@define_command("ci", "build a commit that is on GitHub, in a directory of its own",
                arguments=add_ci_arguments)
def ci_command(args):
    cfg = Settings()
    ci_dir = cfg.need_ci_dir()
    wanted = args.commit or find_pushed_branch(cfg.ws)
    if args.background:
        return _run_later(cfg, ci_dir, wanted)

    # One CI run at a time, and not next to a build in the workspace: two
    # builds at once need more memory than the PC has.
    wait = "sloth-pipeline: waiting for {} to finish ..."
    locks = (allow_only_one_run(cfg.ci_lock,  # noqa: F841
                                wait.format("another CI run")),
             allow_only_one_run(cfg.build_lock, wait.format("the build in the workspace")))

    commit = find_commit(cfg.ws, ci_dir, wanted)
    done = find_newest_build(cfg.archive, commit, kas_config=CI_KAS_CONFIG)
    if args.once and done:
        print(f"sloth-pipeline: CI has built workspace {commit[:7]} already: {done['id']}")
        return 0
    if args.log:
        os.truncate(args.log, 0)  # the run before has ended: its log makes room

    started = datetime.datetime.now().isoformat(timespec="seconds")
    try:
        checkout_files(ci_dir, commit)
        copy_secrets(cfg, ci_dir)
    except StopWithError as stop:
        report_ci_result(cfg, commit, started, 2, f"ERROR: {stop.msg}\n")
        raise
    meta_sloth = git(ci_dir / "meta-sloth", "rev-parse", "--short=7", "HEAD")
    print(f"sloth-pipeline: CI of workspace {commit[:7]}, meta-sloth {meta_sloth}"
          f"  (in {ci_dir})")
    status, output = build_checked_out_commit(ci_dir)
    if status != 130:  # stopped with Ctrl-C: no result to show
        report_ci_result(cfg, commit, started, status, output)
    return status


def _run_later(cfg, ci_dir, wanted):
    """Start this command again in the background, and return at once."""
    log = ci_dir.with_name(ci_dir.name + ".log")
    pid = start_in_background([sys.executable, str(PROGRAM), "ci", wanted, "--once",
                               "--log", str(log)], cfg.ws, log)
    page = actions_page_url(git(cfg.ws, "remote", "get-url", "origin"), "ci-log")
    print(f"sloth-pipeline: CI of {wanted} runs in the background (usually 6 to 10 minutes)\n"
          f"  result:  {page}\n"
          f"  watch:   tail -f {log}\n"
          f"  stop:    kill -INT -- -{pid}")
    return 0
