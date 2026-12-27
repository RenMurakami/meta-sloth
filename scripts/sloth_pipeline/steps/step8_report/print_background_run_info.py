"""Telling the user where to see a run in the background, and how to stop it."""

from sloth_pipeline.tools.git.run_git import git
from sloth_pipeline.tools.github.make_actions_page_url import make_actions_page_url


def print_background_run_info(ws, kind, wanted, note, log, pid):
    """kind: "ci" or "cd".  wanted: the branch or commit it works on.  note: how long it takes."""
    page = make_actions_page_url(git(ws, "remote", "get-url", "origin"), f"{kind}-log")
    print(f"sloth-pipeline: {kind.upper()} of {wanted} runs in the background ({note})\n"
          f"  result:  {page}\n"
          f"  watch:   tail -f {log}\n"
          f"  stop:    kill -INT -- -{pid}")
