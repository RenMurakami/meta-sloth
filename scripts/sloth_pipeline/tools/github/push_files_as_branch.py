"""Putting files on GitHub as a branch of their own."""

from sloth_pipeline.tools.git.run_git import run_git_unattended

# Not the address of a person: everyone can read the commit.
_AUTHOR = ("-c", "user.name=sloth-pipeline", "-c", "user.email=sloth-pipeline@example.invalid")


def push_files_as_branch(directory, url, branch, title):
    """Make the files in directory the only commit of a branch.  False if that failed."""
    for args in (("init", "--quiet"), ("add", "--all", "--force"),
                 (*_AUTHOR, "commit", "--quiet", "--message", title),
                 ("push", "--quiet", "--force", url, f"HEAD:refs/heads/{branch}")):
        if not run_git_unattended("-C", str(directory), *args):
            return False
    return True
