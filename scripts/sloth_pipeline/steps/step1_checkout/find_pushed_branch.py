"""Which branch to build when the user names none."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.git.find_unpushed_work import find_unpushed_work
from sloth_pipeline.tools.git.run_git import git


def find_pushed_branch(ws):
    """The branch of the workspace; stop if GitHub does not have all of its work."""
    branch = git(ws, "symbolic-ref", "--short", "HEAD")
    if not branch:
        stop_with_error("the workspace is on no branch; name a commit: sloth-pipeline ci <commit>")
    missing = find_unpushed_work(ws, branch)
    if missing:
        stop_with_error(f"GitHub does not have this yet: {'; '.join(missing)}.\n"
                        "  CI builds only what is pushed.  "
                        "Commit and push the workspace first, or\n"
                        f"  build what GitHub has now:  sloth-pipeline ci {branch}")
    return branch
