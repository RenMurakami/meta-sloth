"""A CI run, for `ci` and for a push that goes on with `cd`."""

import os

from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.steps.step1_checkout import (
    checkout_files, copy_secrets, find_commit, wait_for_quick_check)
from sloth_pipeline.steps.step2_build import run_build_of_commit
from sloth_pipeline.steps.step8_report import publish_ci_result
from sloth_pipeline.tools.archive.find_ci_build import find_ci_build
from sloth_pipeline.tools.archive.load_builds import load_builds
from sloth_pipeline.tools.archive.set_build_status import CHECKED
from sloth_pipeline.tools.git.run_git import git


def run_ci(cfg, wanted, log=None, pushed=None):
    """Build a commit or branch that is on GitHub and show the result there.

    log: the file with the output of this run, if it is in the background.
    pushed: the commit, if a push has started this run.  Then the quick check on
    GitHub must pass first, and a build of the same files that was at work in the
    meantime is used.  Builds from before the push do not count.
    Returns (commit, build.json or None, exit status).
    """
    ci_dir = cfg.need_ci_dir()
    old_builds = _read_build_ids(cfg)
    # One CI run at a time, and not next to a build in the workspace: two
    # builds at once need more memory than the PC has.
    wait = "sloth-pipeline: waiting for {} to finish ..."
    locks = (allow_only_one_run(cfg.ci_lock,  # noqa: F841
                                wait.format("another CI run")),
             allow_only_one_run(cfg.build_lock, wait.format("the build in the workspace")))

    commit = find_commit(cfg.ws, ci_dir, wanted)
    if pushed and commit != pushed:
        print(f"sloth-pipeline: {wanted} is at {commit[:7]} now, so {pushed[:7]} is not built")
        return commit, None, 0
    if log:
        os.truncate(log, 0)  # the run before has ended: its log makes room
    if pushed:
        if not wait_for_quick_check(cfg, commit):
            return commit, None, 1
        build = find_ci_build(cfg.archive, ci_dir, commit, ignore=old_builds)
        if build:
            print(f"sloth-pipeline: {build['id']} has just been built from the same files, "
                  f"so workspace {commit[:7]} takes its result")
            publish_ci_result(cfg, commit, build)
            return commit, build, 0 if build["status"] == CHECKED else 1
    return commit, *_build_commit(cfg, ci_dir, commit)


def _build_commit(cfg, ci_dir, commit):
    """Build it and show the result, also if it cannot begin.  Returns (build.json, exit status)."""
    old_builds = _read_build_ids(cfg)
    try:
        checkout_files(ci_dir, commit)
        copy_secrets(cfg, ci_dir)
    except StopWithError as stop:
        publish_ci_result(cfg, commit, None, f"ERROR: {stop.msg}\n")
        raise
    meta_sloth = git(ci_dir / "meta-sloth", "rev-parse", "--short=7", "HEAD")
    print(f"sloth-pipeline: CI of workspace {commit[:7]}, meta-sloth {meta_sloth}"
          f"  (in {ci_dir})")
    status, output = run_build_of_commit(ci_dir)
    build = find_ci_build(cfg.archive, ci_dir, commit, ignore=old_builds)
    if status != 130:  # stopped with Ctrl-C: no result to show
        publish_ci_result(cfg, commit, build, output)
    return build, status


def _read_build_ids(cfg):
    return {build["id"] for build in load_builds(cfg.archive)}
