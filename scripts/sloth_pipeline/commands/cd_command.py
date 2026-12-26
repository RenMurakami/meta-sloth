"""sloth-pipeline cd [COMMIT]: deliver the build of a commit that passed CI.

COMMIT is a commit or a branch of the workspace repository on GitHub.  Nothing is
built: sloth-image of the CI build goes to hawkBit and is assigned to the board.
The board fetches it by itself and starts it at the next power-on.  The result
goes to GitHub Actions, like that of `ci`.

Running it again does no harm: what is done already is left out.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.keep_output import keep_output
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout.find_commit import find_commit
from sloth_pipeline.steps.step1_checkout.find_pushed_branch import find_pushed_branch
from sloth_pipeline.steps.step4_install.deliver_with_hawkbit import deliver_with_hawkbit
from sloth_pipeline.steps.step4_install.find_build_that_passed_ci import find_build_that_passed_ci
from sloth_pipeline.steps.step8_report.make_report import make_report
from sloth_pipeline.steps.step8_report.send_result_to_github import send_result_to_github
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitRefused, HawkbitUnreachable
from sloth_pipeline.tools.hawkbit.read_hawkbit_login import read_hawkbit_login


def add_cd_arguments(parser):
    parser.add_argument("commit", nargs="?",
                        help="commit or branch of the workspace (default: the current branch)")


@define_command("cd", "deliver a build that passed CI to the board, through hawkBit",
                arguments=add_cd_arguments)
def cd_command(args):
    cfg = Settings()
    ci_dir = cfg.need_ci_dir()
    wanted = args.commit or find_pushed_branch(cfg.ws)
    # CI may be building this very commit.
    lock = allow_only_one_run(  # noqa: F841
        cfg.ci_lock, "sloth-pipeline: waiting for the CI run to finish ...")
    commit = find_commit(cfg.ws, ci_dir, wanted)
    name, error = f"workspace {commit[:7]}", None
    with keep_output() as log:
        try:
            build = find_build_that_passed_ci(cfg.archive, ci_dir, commit)
            name = build["id"]
            server = read_hawkbit_login(cfg.hawkbit_url, cfg.hawkbit_login)
            deliver_with_hawkbit(server, cfg.archive, name, cfg.hawkbit_target)
        except StopWithError as stop:
            error = stop.msg
        except (HawkbitRefused, HawkbitUnreachable) as e:
            error = str(e)
        print(f"\nsloth-pipeline: {name}: delivery FAIL: {error}" if error else
              f"\nsloth-pipeline: {name}: delivered")
    parts = {"delivery": (error is None, log.getvalue())}
    send_result_to_github(cfg, make_report("cd", name, commit, parts, finished=False))
    return 1 if error else 0
