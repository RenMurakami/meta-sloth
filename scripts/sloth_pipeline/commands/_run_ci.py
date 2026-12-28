"""A CI run, for `ci` and for a push that goes on with `cd`."""

import datetime
import os

from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.config.default_settings import CI_KAS_CONFIG
from sloth_pipeline.steps.step1_checkout import (
    checkout_files, copy_secrets, find_commit, wait_for_quick_check)
from sloth_pipeline.steps.step2_build import run_build_of_commit
from sloth_pipeline.steps.step8_report import publish_ci_result
from sloth_pipeline.tools.archive.find_newest_build import find_newest_build
from sloth_pipeline.tools.git.run_git import git


def run_ci(cfg, wanted, log=None, once=False, after_push=False):
    """Build a commit or branch that is on GitHub and show the result there.

    log: the file with the output of this run, if it is in the background.  once: do
    nothing if CI has built the commit already.  after_push: a job on GitHub waits for
    the result, so send one in any case, but build only if the quick check has passed.
    Returns (commit, exit status).
    """
    ci_dir = cfg.need_ci_dir()
    # One CI run at a time, and not next to a build in the workspace: two
    # builds at once need more memory than the PC has.
    wait = "sloth-pipeline: waiting for {} to finish ..."
    locks = (allow_only_one_run(cfg.ci_lock,  # noqa: F841
                                wait.format("another CI run")),
             allow_only_one_run(cfg.build_lock, wait.format("the build in the workspace")))

    commit = find_commit(cfg.ws, ci_dir, wanted)
    done = find_newest_build(cfg.archive, commit, kas_config=CI_KAS_CONFIG)
    if once and done:
        print(f"sloth-pipeline: CI has built workspace {commit[:7]} already: {done['id']}")
        if after_push:
            publish_ci_result(cfg, commit, done["started"], 0, "")
        return commit, 0
    if log:
        os.truncate(log, 0)  # the run before has ended: its log makes room
    if after_push and not wait_for_quick_check(cfg, commit):
        return commit, 1
    return commit, _build_commit(cfg, ci_dir, commit)


def _build_commit(cfg, ci_dir, commit):
    """Build it and show the result, also if it cannot begin.  Returns the exit status."""
    started = datetime.datetime.now().isoformat(timespec="seconds")
    try:
        checkout_files(ci_dir, commit)
        copy_secrets(cfg, ci_dir)
    except StopWithError as stop:
        publish_ci_result(cfg, commit, started, 2, f"ERROR: {stop.msg}\n")
        raise
    meta_sloth = git(ci_dir / "meta-sloth", "rev-parse", "--short=7", "HEAD")
    print(f"sloth-pipeline: CI of workspace {commit[:7]}, meta-sloth {meta_sloth}"
          f"  (in {ci_dir})")
    status, output = run_build_of_commit(ci_dir)
    if status != 130:  # stopped with Ctrl-C: no result to show
        publish_ci_result(cfg, commit, started, status, output)
    return status
