"""Sending a result to GitHub."""

import tempfile
from pathlib import Path

from sloth_pipeline.steps.step8_report.find_private_values import find_private_values
from sloth_pipeline.steps.step8_report.write_report_files import write_report_files
from sloth_pipeline.tools.git.run_git import git
from sloth_pipeline.tools.github.actions_page_url import actions_page_url
from sloth_pipeline.tools.github.push_files_as_branch import push_files_as_branch

# Holds one commit, the newest result.  The Actions page keeps the older ones.
BRANCH = "ci-log"


def send_result_to_github(cfg, name, commit, parts):
    """Push the result; its workflow then shows it.  False if that failed."""
    url = git(cfg.ws, "remote", "get-url", "origin")
    with tempfile.TemporaryDirectory() as tmp:
        title = write_report_files(Path(tmp), name, commit, parts, find_private_values(cfg))
        return push_files_as_branch(tmp, url, BRANCH, title)


def result_page_url(cfg):
    """Where the results are to be seen."""
    return actions_page_url(git(cfg.ws, "remote", "get-url", "origin"), BRANCH)
