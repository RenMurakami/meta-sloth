"""Sending a report to GitHub."""

import tempfile
from pathlib import Path

from sloth_pipeline.steps.step8_report.find_private_values import find_private_values
from sloth_pipeline.steps.step8_report.write_report_files import write_report_files
from sloth_pipeline.tools.git.run_git import git
from sloth_pipeline.tools.github.make_actions_page_url import make_actions_page_url
from sloth_pipeline.tools.github.push_files_as_branch import push_files_as_branch


def send_result_to_github(cfg, report):
    """Push the report; its workflow then shows it.  Say where, or that it failed.

    True if it was sent.
    """
    url = git(cfg.ws, "remote", "get-url", "origin")
    with tempfile.TemporaryDirectory() as tmp:
        write_report_files(Path(tmp), report, find_private_values(cfg))
        sent = push_files_as_branch(tmp, url, report.branch, report.title)
    page = make_actions_page_url(url, report.branch)
    print(f"sloth-pipeline: result on GitHub: {page}" if sent else
          "sloth-pipeline: the result was not sent to GitHub (see the message of git above)")
    return sent
