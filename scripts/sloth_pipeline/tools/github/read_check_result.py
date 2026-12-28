"""The result of a job on GitHub Actions."""

import urllib.parse

from sloth_pipeline.tools.github.call_github import call_github


def read_check_result(api, ws, commit, job):
    """True if a job has passed for a commit, False if not, None if it has not ended.

    job: its name on the page.  It may have run more than once, for two branches.
    """
    name = urllib.parse.urlencode({"check_name": job})
    runs = call_github(api, ws, f"commits/{commit}/check-runs?{name}")["check_runs"]
    if not runs or any(run["status"] != "completed" for run in runs):
        return None
    return all(run["conclusion"] == "success" for run in runs)
