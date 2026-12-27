"""sloth-pipeline cd [COMMIT]: deliver the build of a commit that passed CI.

COMMIT is a commit or a branch of the workspace repository on GitHub.  Nothing is
built: sloth-image of the CI build goes to hawkBit and is assigned to the board.
The board fetches it by itself and starts it at the next power-on.  Then Gates 2
and 4 run on it, and the board goes back to the old build if one fails.  The
result goes to GitHub Actions, like that of `ci`.

If the board is not switched on within an hour, run it again later: what is done
already is left out.

The Git hook (hook_command.py) calls it with --background after a push.
"""

import argparse
import os

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout.ci_clone import find_commit
from sloth_pipeline.steps.step1_checkout.find_pushed_branch import find_pushed_branch
from sloth_pipeline.steps.step4_install.connect_to_started_build import connect_to_started_build
from sloth_pipeline.steps.step4_install.deliver_with_hawkbit import deliver_with_hawkbit
from sloth_pipeline.steps.step4_install.wait_for_ci_build import wait_for_ci_build
from sloth_pipeline.steps.step4_install.wait_for_start import wait_for_start
from sloth_pipeline.steps.step7_rollback.run_gates_with_rollback import run_gates_with_rollback
from sloth_pipeline.steps.step8_report.make_report import make_report
from sloth_pipeline.steps.step8_report.print_background_run_info import print_background_run_info
from sloth_pipeline.steps.step8_report.record_part import record_part
from sloth_pipeline.steps.step8_report.send_result_to_github import send_result_to_github
from sloth_pipeline.tools.process.start_pipeline_in_background import (
    start_pipeline_in_background)


def _add_cd_arguments(parser):
    parser.add_argument("commit", nargs="?",
                        help="commit or branch of the workspace (default: the current branch)")
    parser.add_argument("--background", action="store_true",
                        help="return at once and do the work in the background")
    # Where --background sends the output.
    parser.add_argument("--log", help=argparse.SUPPRESS)


@define_command("cd", "deliver a build that passed CI to the board, through hawkBit",
                arguments=_add_cd_arguments)
def cd_command(args):
    cfg = Settings()
    address, ci_dir = cfg.need_board(), cfg.need_ci_dir()
    wanted = args.commit or find_pushed_branch(cfg.ws)
    if args.background:
        log = ci_dir.with_name("sloth-cd.log")
        pid = start_pipeline_in_background(cfg.ws, ["cd", wanted], log)
        print_background_run_info(cfg.ws, "cd", wanted,
                                "it waits until the board is switched off and on", log, pid)
        return 0

    parts = {}
    # CI works in the same directory.
    with allow_only_one_run(cfg.ci_lock, "sloth-pipeline: waiting for the CI run to finish ..."):
        commit = find_commit(cfg.ws, ci_dir, wanted)
    if args.log:
        os.truncate(args.log, 0)  # only the newest run
    build = record_part(parts, "delivery", wait_for_ci_build, cfg, commit)
    name = build["id"] if build else f"workspace {commit[:7]}"

    if not build:
        return _send_report(cfg, name, commit, parts)
    # Nobody else changes the board while it is checked.  During the wait for the
    # power-on the lock is free, so that a newer build can take over.
    busy = "sloth-pipeline: waiting for another cd to finish ..."
    with allow_only_one_run(cfg.cd_lock, busy):
        update = record_part(parts, "delivery", deliver_with_hawkbit, cfg, name)
    if not update:
        return _send_report(cfg, name, commit, parts)
    _send_report(cfg, name, commit, parts, finished=False)
    print()
    try:
        started = record_part(parts, "start", wait_for_start, update, address,
                            cfg.archive, name)
    except KeyboardInterrupt:
        started = False
    if started is False:
        print(f"\nsloth-pipeline: {name}: the board has not started it yet.  "
              f"To go on later:  sloth-pipeline cd {wanted}")
        return 0
    if started:
        with allow_only_one_run(cfg.cd_lock, busy):
            now = record_part(parts, "start", connect_to_started_build, update, address, name)
            if now:
                parts.update(run_gates_with_rollback(address, cfg.archive, now))
    return _send_report(cfg, name, commit, parts)


def _send_report(cfg, name, commit, parts, finished=True):
    """Show the result here and on GitHub.  Return the exit status of cd."""
    result = make_report("cd", name, commit, parts, finished)
    print(f"\nsloth-pipeline: {result.title}")
    send_result_to_github(cfg, result)
    return 1 if result.state == "failure" else 0
