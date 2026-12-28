"""Telling the user where to see a run in the background, and how to stop it."""

from sloth_pipeline.tools.github.repository import make_workflow_page_url

# In .github/workflows/ of the workspace: the quick check, CI and CD of a push, in order.
_WORKFLOW = "pipeline.yml"


def print_run_info(ws, kind, wanted, note, log, pid):
    """kind: "ci" or "cd".  wanted: the branch or commit it works on.  note: how long it takes."""
    print(f"sloth-pipeline: {kind.upper()} of {wanted} runs in the background ({note})\n"
          f"  result:  {make_workflow_page_url(ws, _WORKFLOW)}\n"
          f"  watch:   tail -f {log}\n"
          f"  stop:    kill -INT -- -{pid}")
