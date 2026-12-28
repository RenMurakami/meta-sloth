"""Starting a workflow on GitHub Actions."""

from sloth_pipeline.tools.github.call_github import GithubError, call_github

# GitHub only starts a workflow that is on the default branch.
_BRANCH = "main"
_HINTS = {403: "the login may not start workflows",
          404: f"the workflow is not on {_BRANCH}, or the login may not start it"}


def start_workflow(api, ws, workflow, inputs):
    """Run a workflow file of the workspace.  Return the address of the run.

    The file needs `on: workflow_dispatch`.  inputs: {name: text}, at most 65,535
    characters in all.
    """
    run = call_github(api, ws, f"actions/workflows/{workflow}/dispatches",
                      {"ref": _BRANCH, "inputs": inputs}, _HINTS)
    if "html_url" not in run:
        raise GithubError("GitHub gave an answer without the address of the run")
    return run["html_url"]
