"""The end of a CI run: send its result."""

from sloth_pipeline.config.default_settings import CI_KAS_CONFIG
from sloth_pipeline.steps.step8_report.collect_results import collect_results
from sloth_pipeline.steps.step8_report.make_report import make_report
from sloth_pipeline.steps.step8_report.send_result_to_github import send_result_to_github
from sloth_pipeline.tools.archive.find_newest_build import find_newest_build


def publish_ci_result(cfg, commit, started, status, output):
    """Send the result of the CI build that started then.  A problem here does not change it."""
    build = find_newest_build(cfg.archive, commit, since=started, kas_config=CI_KAS_CONFIG)
    if build:
        name = build["id"]
        parts = collect_results(build, cfg.archive / name)
    else:  # it stopped before it had an ID
        name = f"workspace {commit[:7]}"
        parts = {"build": (status == 0, output)}
    if not send_result_to_github(cfg, make_report("ci", name, commit, parts)) and build:
        print(f"  Send it later:  sloth-pipeline report {name}")
