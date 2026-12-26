"""sloth-pipeline cd [COMMIT]: deliver the build of a commit that passed CI.

COMMIT is a commit or a branch of the workspace repository on GitHub.  Nothing is
built: sloth-image of the CI build goes to hawkBit and is assigned to the board.
The board fetches it by itself and starts it at the next power-on.  Then Gates 2
and 4 run on it, and the board goes back to the old build if one fails.  The
result goes to GitHub Actions, like that of `ci`.

If the board is not switched on within an hour, run it again later: what is done
already is left out.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.keep_output import keep_output
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout.find_commit import find_commit
from sloth_pipeline.steps.step1_checkout.find_pushed_branch import find_pushed_branch
from sloth_pipeline.steps.step4_install.connect_to_started_build import connect_to_started_build
from sloth_pipeline.steps.step4_install.deliver_with_hawkbit import deliver_with_hawkbit
from sloth_pipeline.steps.step4_install.find_build_that_passed_ci import find_build_that_passed_ci
from sloth_pipeline.steps.step4_install.wait_for_start import wait_for_start
from sloth_pipeline.steps.step7_rollback.run_gates_or_go_back import run_gates_or_go_back
from sloth_pipeline.steps.step8_report.make_report import make_report
from sloth_pipeline.steps.step8_report.send_result_to_github import send_result_to_github
from sloth_pipeline.tools.board.ssh import BoardUnreachable
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitRefused, HawkbitUnreachable

ERRORS = (HawkbitRefused, HawkbitUnreachable, BoardUnreachable)


def add_cd_arguments(parser):
    parser.add_argument("commit", nargs="?",
                        help="commit or branch of the workspace (default: the current branch)")


@define_command("cd", "deliver a build that passed CI to the board, through hawkBit",
                arguments=add_cd_arguments)
def cd_command(args):
    cfg = Settings()
    address, ci_dir = cfg.need_board(), cfg.need_ci_dir()
    wanted = args.commit or find_pushed_branch(cfg.ws)
    parts = {}
    # CI may be building this very commit.
    with allow_only_one_run(cfg.ci_lock, "sloth-pipeline: waiting for the CI run to finish ..."):
        commit = find_commit(cfg.ws, ci_dir, wanted)
        build = _run_part(parts, "delivery", find_build_that_passed_ci, cfg.archive, ci_dir, commit)
    name = build["id"] if build else f"workspace {commit[:7]}"

    def report(finished=True):
        result = make_report("cd", name, commit, parts, finished)
        print(f"\nsloth-pipeline: {result.title}")
        send_result_to_github(cfg, result)
        return 1 if result.state == "failure" else 0

    if not build:
        return report()
    # Nobody else changes the board while it is checked.  During the wait for the
    # power-on the lock is free, so that a newer build can take over.
    busy = "sloth-pipeline: waiting for another cd to finish ..."
    with allow_only_one_run(cfg.cd_lock, busy):
        update = _run_part(parts, "delivery", deliver_with_hawkbit, cfg, name)
    if not update:
        return report()
    report(finished=False)
    print()
    try:
        started = _run_part(parts, "start", wait_for_start, update, cfg.archive, name)
    except KeyboardInterrupt:
        started = False
    if started is False:
        print(f"\nsloth-pipeline: {name}: the board has not started it yet.  "
              f"To go on later:  sloth-pipeline cd {wanted}")
        return 0
    if started:
        with allow_only_one_run(cfg.cd_lock, busy):
            now = _run_part(parts, "start", connect_to_started_build, update, address, name)
            if now:
                parts.update(run_gates_or_go_back(address, cfg.archive, now))
    return report()


def _run_part(parts, part, action, *args):
    """Return action(*args), or None after an error.  Add what it printed to parts[part]."""
    _, before = parts.get(part, (True, ""))
    result = None
    with keep_output() as log:
        try:
            result = action(*args)
        except StopWithError:
            pass  # it has printed why
        except ERRORS as e:
            print(f"sloth-pipeline: {e}")
    parts[part] = (result is not None, before + log.getvalue())
    return result
