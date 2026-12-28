"""What `ci --background` and `cd --background` do: the Git hook calls them after a push."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.steps.step8_report import print_run_info
from sloth_pipeline.tools.git.pushed_commit import read_pushed_commit
from sloth_pipeline.tools.process.background_run import find_background_run, start_background_run


def start_after_push(cfg, kind, wanted, note, log):
    """Start "ci" or "cd" in the background, unless it is at work on the same commit now.

    Git calls the hook also for a push without news.  A run that has ended does not
    count: the commit is built again.  note: how long it takes.
    """
    commit = read_pushed_commit(cfg.ws, wanted)
    if not commit:
        stop_with_error(f"{wanted} is not on GitHub.  Push the workspace first")
    arguments = [kind, wanted, "--after-push", commit]
    run = f"{kind.upper()} of {wanted}"
    pid = find_background_run(arguments, log)
    if pid:
        headline = f"{run} already runs for {commit[:7]}, so nothing new is started"
    else:
        headline = f"{run} runs in the background ({note})"
        pid = start_background_run(cfg.ws, arguments, log)
    print_run_info(cfg.ws, headline, log, pid)
