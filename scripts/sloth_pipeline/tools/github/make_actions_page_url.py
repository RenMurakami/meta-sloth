"""The address of the Actions page."""

import re


def make_actions_page_url(url, branch):
    """The page that lists the runs of a branch, or the branch name if url is not GitHub."""
    repo = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", url)
    return (f"https://github.com/{repo[1]}/actions?query=branch%3A{branch}" if repo
            else f"branch {branch}")
