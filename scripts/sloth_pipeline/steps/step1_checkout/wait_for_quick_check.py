"""Waiting for the quick check of a commit, which runs on GitHub's own machine."""

import time

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.github.call_github import GithubError
from sloth_pipeline.tools.github.read_check_result import read_check_result

# The first job of .github/workflows/pipeline.yml in the workspace.
_JOB = "1. Quick check"
# The check needs a minute, but it may have to wait for a free machine.
_TIMEOUT = 30 * 60


def wait_for_quick_check(cfg, commit):
    """Has the check of this commit passed?  Stop if GitHub does not tell in time."""
    print(f"Quick check of workspace {commit[:7]}: waiting for GitHub")
    problem = f'it has no result of "{_JOB}"'
    deadline = time.monotonic() + _TIMEOUT
    while time.monotonic() < deadline:
        try:
            passed = read_check_result(cfg.github_api, cfg.ws, commit, _JOB)
        except GithubError as e:  # it may work the next time
            problem = str(e)
        else:
            if passed is not None:
                print("  passed" if passed else "  FAILED: nothing is built")
                return passed
        time.sleep(10)
    stop_with_error(f"no quick check within {_TIMEOUT // 60} minutes: {problem}")
