"""One request to the API of GitHub.  The other files here all use this one."""

import http.client
import json
import urllib.error
import urllib.request

from sloth_pipeline.tools.git.run_git import read_git_password
from sloth_pipeline.tools.github.repository import find_github_repository


class GithubError(Exception):
    """GitHub did not do what it was asked for."""


def call_github(api, ws, path, data=None, hints=None):
    """Send data as JSON, or only read if there is none.  Return the answer as Python values.

    path: what follows /repos/OWNER/NAME/ of the workspace.  hints: {HTTP status:
    what it means here}.
    """
    repository, password = _find_repository_with_login(ws)
    request = urllib.request.Request(
        f"{api}/repos/{repository}/{path}", None if data is None else json.dumps(data).encode(),
        {"Authorization": f"Bearer {password}", "Accept": "application/vnd.github+json",
         "Content-Type": "application/json", "X-GitHub-Api-Version": "2026-03-10"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        meaning = {401: "the login is wrong, or it has expired", **(hints or {})}
        raise GithubError(f"GitHub refused {path}: HTTP {e.code}, "
                          f"{meaning.get(e.code, e.reason)}") from None
    except (OSError, http.client.HTTPException) as e:
        raise GithubError(f"GitHub does not answer: {str(e) or type(e).__name__}") from None
    except ValueError:
        raise GithubError(f"GitHub gave no JSON for {path}") from None


def _find_repository_with_login(ws):
    """(owner/name, password), both as `git push` uses them."""
    repository = find_github_repository(ws)
    if not repository:
        raise GithubError(f"The remote origin of {ws} is not there")
    password = read_git_password(ws, f"https://github.com/{repository}.git")
    if not password:
        raise GithubError("git has no password for https://github.com")
    return repository, password
