"""The files of a commit."""

from sloth_pipeline.tools.git.run_git import git_or_stop


def checkout_files(ci_dir, commit):
    """Put the files of the commit into ci_dir, with the submodules it records."""
    git_or_stop("-C", str(ci_dir), "checkout", "--quiet", "--force", "--detach", commit)
    git_or_stop("-C", str(ci_dir), "submodule", "--quiet", "sync")
    git_or_stop("-C", str(ci_dir), "submodule", "--quiet", "update", "--init", "--force",
                problem="Is the meta-sloth commit it records pushed?")
