"""Sending a report to GitHub."""

import tempfile
from pathlib import Path

from sloth_pipeline.steps.step8_report.upload._pack_report_files import pack_report_files
from sloth_pipeline.steps.step8_report.privacy.find_private_values import find_private_values
from sloth_pipeline.steps.step8_report.content.make_report import WORKFLOWS
from sloth_pipeline.steps.step8_report.upload.write_report_files import write_report_files
from sloth_pipeline.tools.github.call_github import GithubError
from sloth_pipeline.tools.github.start_workflow import start_workflow


def send_result_to_github(cfg, report):
    """Start the workflow that shows the report.  Say where, or why that failed.

    True if it was sent.
    """
    with tempfile.TemporaryDirectory() as tmp:
        write_report_files(Path(tmp), report, find_private_values(cfg))
        inputs = {"title": report.title, "report": pack_report_files(Path(tmp))}
    try:
        page = start_workflow(cfg.github_api, cfg.ws, WORKFLOWS[report.kind], inputs)
    except GithubError as e:
        print(f"sloth-pipeline: the result was not sent to GitHub.  {e}")
        return False
    print(f"sloth-pipeline: result on GitHub: {page}")
    return True
