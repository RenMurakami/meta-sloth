"""The end of a CI run: send its result."""

from sloth_pipeline.steps.step8_report.content.collect_results import collect_results
from sloth_pipeline.steps.step8_report.content.make_report import make_report
from sloth_pipeline.steps.step8_report.upload.send_result_to_github import send_result_to_github


def publish_ci_result(cfg, commit, build, output=""):
    """Send the result of a build for this commit.  A problem here does not change it.

    build: its build.json, or None if it stopped before it had an ID.  Then output
    says why.
    """
    if build:
        name = build["id"]
        parts = collect_results(build, cfg.archive / name)
    else:
        name = f"workspace {commit[:7]}"
        parts = {"build": (False, output)}
    if not send_result_to_github(cfg, make_report("ci", name, commit, parts)) and build:
        print(f"  Send it later:  sloth-pipeline report {name}")
