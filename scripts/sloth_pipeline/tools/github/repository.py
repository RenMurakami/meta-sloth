"""The repository of the workspace on GitHub, and its pages."""

import re

from sloth_pipeline.tools.git.run_git import git


def find_github_repository(ws):
    """The remote "origin" as owner/name, or None if it is not on GitHub."""
    url = git(ws, "config", "--get", "remote.origin.url") or ""
    found = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", url)
    return found[1] if found else None


def make_workflow_page_url(ws, workflow):
    """The page that lists the runs of a workflow file."""
    repository = find_github_repository(ws)
    return (f"https://github.com/{repository}/actions/workflows/{workflow}" if repository
            else f"nowhere: origin of {ws} is not on GitHub")
