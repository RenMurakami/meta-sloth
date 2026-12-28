"""sloth-pipeline ci [COMMIT]: build what was pushed, apart from the work in progress.

COMMIT is a commit or a branch of the workspace repository on GitHub.  It is
checked out in its own directory ($SLOTH_CI_DIR), with the meta-sloth commit it
records and every other layer at its pinned commit.  The `sloth-pipeline build`
of that commit then builds there and puts the result into the usual archive.
The logs, without private values, are shown on GitHub Actions (steps/step8_report/).
_run_ci.py has the order of all this.

The Git hook (hook.py) calls it with --background after a push.
"""

from sloth_pipeline.commands._define_command import define_command
from sloth_pipeline.commands._run_ci import run_ci
from sloth_pipeline.commands._start_after_push import start_after_push
from sloth_pipeline.common.command_arguments import add_commit_arguments
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout import find_pushed_branch


def _add_ci_arguments(parser):
    add_commit_arguments(
        parser, background="after a push: return at once; in the background wait for the quick "
                           "check on GitHub, then build")


@define_command("ci", "build a commit that is on GitHub, in a directory of its own",
                arguments=_add_ci_arguments)
def ci_command(args):
    cfg = Settings()
    ci_dir = cfg.need_ci_dir()
    wanted = args.commit or find_pushed_branch(cfg.ws)
    if args.background:
        log = ci_dir.with_name(ci_dir.name + ".log")
        start_after_push(cfg, "ci", wanted, "usually 7 to 11 minutes", log)
        return 0
    _, _, status = run_ci(cfg, wanted, args.log, pushed=args.after_push)
    return status
