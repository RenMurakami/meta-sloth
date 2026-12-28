"""sloth-pipeline cd [COMMIT]: deliver the build of a commit that passed CI.

COMMIT is a commit or a branch of the workspace repository on GitHub.  Nothing is
built: sloth-image of the CI build goes to hawkBit and is assigned to the board.
The board fetches it by itself and starts it at the next power-on.  Then Gates 2
and 4 run on it, and the board goes back to the old build if one fails.  The
result goes to GitHub Actions, like that of `ci`.

If the board is not switched on within an hour, run it again later: what is done
already is left out.

The Git hook (hook.py) calls it with --background after a push.  Then the commit goes
through everything in order: the quick check on GitHub, CI on this PC, the delivery.
"""

from sloth_pipeline.commands._define_command import define_command
from sloth_pipeline.commands._run_ci import run_ci
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.command_arguments import add_commit_arguments
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout import find_commit, find_pushed_branch
from sloth_pipeline.steps.step4_install import (
    connect_to_started_build, deliver_with_hawkbit, wait_for_ci_build, wait_for_start)
from sloth_pipeline.steps.step7_rollback import run_gates_with_rollback
from sloth_pipeline.steps.step8_report import (
    make_report, print_run_info, record_part, send_result_to_github)
from sloth_pipeline.tools.process.start_pipeline_in_background import (
    start_pipeline_in_background)


def _add_cd_arguments(parser):
    add_commit_arguments(
        parser, background="after a push: return at once; in the background wait for the quick "
                           "check on GitHub, run CI, then deliver")


@define_command("cd", "deliver a build that passed CI to the board, through hawkBit",
                arguments=_add_cd_arguments)
def cd_command(args):
    cfg = Settings()
    address, ci_dir = cfg.need_board(), cfg.need_ci_dir()
    wanted = args.commit or find_pushed_branch(cfg.ws)
    if args.background:
        log = ci_dir.with_name("sloth-cd.log")
        pid = start_pipeline_in_background(cfg.ws, ["cd", wanted, "--after-push"], log)
        print_run_info(cfg.ws, "cd", wanted, "CI first; later it waits until the board is "
                       "switched off and on", log, pid)
        return 0

    if args.after_push:
        commit, status = run_ci(cfg, wanted, args.log, after_push=True)
        if status:
            print("\nsloth-pipeline: nothing is delivered")
            return status
        print()
    else:
        # CI works in the same directory.
        with allow_only_one_run(cfg.ci_lock,
                                "sloth-pipeline: waiting for the CI run to finish ..."):
            commit = find_commit(cfg.ws, ci_dir, wanted)
    return _deliver_build(cfg, address, wanted, commit)


def _deliver_build(cfg, address, wanted, commit):
    """Bring the build of a commit onto the board.  Return the exit status of cd."""
    parts = {}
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
