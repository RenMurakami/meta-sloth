"""The end of a CI run: send its result."""

from sloth_pipeline.steps.step8_report.collect_results import collect_results
from sloth_pipeline.steps.step8_report.send_result_to_github import (
    result_page_url, send_result_to_github)
from sloth_pipeline.tools.archive.find_newest_build import find_newest_build


def report_ci_result(cfg, commit, started, status, output):
    """Send the result of the build that started then.  A problem here does not change it."""
    build = find_newest_build(cfg.archive, commit, since=started)
    if build:
        name = build["id"]
        parts = collect_results(build, cfg.archive / name)
    else:  # it stopped before it had an ID
        name = f"workspace {commit[:7]}"
        parts = {"build": (status == 0, output)}
    if send_result_to_github(cfg, name, commit, parts):
        print(f"sloth-pipeline: result on GitHub: {result_page_url(cfg)}")
    else:
        print("sloth-pipeline: the result was not sent to GitHub (see the message of git above)."
              + (f"\n  Send it later:  sloth-pipeline report {name}" if build else ""))
