"""Starting a workflow on GitHub Actions."""

import http.client
import json
import urllib.error
import urllib.request

from sloth_pipeline.tools.git.run_git import read_git_password
from sloth_pipeline.tools.github.repository import find_github_repository

# GitHub only starts a workflow that is on the default branch.
_BRANCH = "main"
_HINTS = {401: "the login is wrong, or it has expired",
          403: "the login may not start workflows",
          404: f"the workflow is not on {_BRANCH}, or the login may not start it"}


class GithubError(Exception):
    """GitHub did not start the workflow."""


def start_workflow(api, ws, workflow, inputs):
    """Run a workflow file of the workspace.  Return the address of the run.

    The file needs `on: workflow_dispatch`.  inputs: {name: text}, at most 65,535
    characters in all.
    """
    repository, password = _find_repository_with_login(ws)
    request = urllib.request.Request(
        f"{api}/repos/{repository}/actions/workflows/{workflow}/dispatches",
        json.dumps({"ref": _BRANCH, "inputs": inputs}).encode(),
        {"Authorization": f"Bearer {password}", "Accept": "application/vnd.github+json",
         "Content-Type": "application/json", "X-GitHub-Api-Version": "2026-03-10"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)["html_url"]
    except urllib.error.HTTPError as e:
        raise GithubError(f"GitHub refused {workflow}: HTTP {e.code}, "
                          f"{_HINTS.get(e.code, e.reason)}") from None
    except (OSError, http.client.HTTPException) as e:
        raise GithubError(f"GitHub does not answer: {str(e) or type(e).__name__}") from None
    except (ValueError, KeyError):
        raise GithubError("GitHub gave an answer without the address of the run") from None


def _find_repository_with_login(ws):
    """(owner/name, password), both as `git push` uses them."""
    repository = find_github_repository(ws)
    if not repository:
        raise GithubError(f"The remote origin of {ws} is not there")
    password = read_git_password(ws, f"https://github.com/{repository}.git")
    if not password:
        raise GithubError("git has no password for https://github.com")
    return repository, password
