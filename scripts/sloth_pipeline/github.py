"""Show the result of a build on GitHub Actions.

GitHub's machines have too little disk for a build, so the PC builds and sends
only the result: one commit on the branch ci-log, which replaces the one before.
It holds the logs, without private values (redact.py), and the workflow in
ci-log/ that prints them: one step per part, green or red.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import redact
from .config import IMAGES

BRANCH = "ci-log"
FILES = Path(__file__).parent / "ci-log"

# The parts of a result, in the order of the steps in ci-log.yml.
TITLES = {"build": "Build",
          **{f"gate1-{kind}": f"Gate 1: {image}" for kind, image in IMAGES.items()}}

# Not the address of a person: everyone can read the commit.
AUTHOR = ("-c", "user.name=sloth-pipeline", "-c", "user.email=sloth-pipeline@example.invalid")


def parts_of(record, directory):
    """{part: (passed, log)} of an archived build."""
    parts = {"build": (record.get("kas_exit") == 0, _read(directory / "build.log"))}
    for kind in IMAGES:
        gate1 = record.get("images", {}).get(kind, {}).get("gate1")
        if gate1:
            parts[f"gate1-{kind}"] = (gate1["verdict"] == "pass",
                                      _read(directory / f"gate1-{kind}.txt"))
    return parts


def write(dest, name, commit, parts, values):
    """Write what is sent into dest; return its title.  commit: of the workspace."""
    passed = all(ok for ok, _ in parts.values())
    title = f"{name}: {'PASS' if passed else 'FAIL'}"
    summary = [f"## {title}", "", f"Workspace commit {commit}", "", "| Part | Result |", "|---|---|"]
    details = []
    for part, (ok, log) in parts.items():
        log = _without_private(log, values)
        (dest / f"{part}.txt").write_text(log)
        (dest / f"{part}.status").write_text(f"{0 if ok else 1}\n")
        summary.append(f"| {TITLES[part]} | {'✅' if ok else '❌'} |")
        if part != "build":
            details += ["", "```", log.rstrip(), "```"]
        elif not ok:
            lines = log.splitlines()
            errors = [line for line in lines if "ERROR" in line] or lines
            details += ["", "```", *errors[-30:], "```"]
    (dest / "summary.md").write_text("\n".join(summary + details) + "\n")
    (dest / "commit").write_text(commit + "\n")
    (dest / "state").write_text("success\n" if passed else "failure\n")
    (dest / "title").write_text(title + "\n")
    shutil.copy(FILES / "show.sh", dest)
    workflows = dest / ".github" / "workflows"
    workflows.mkdir(parents=True)
    shutil.copy(FILES / "ci-log.yml", workflows)
    return title


def send(url, name, commit, parts, values):
    """Push the result to the branch ci-log of url; False if that failed."""
    with tempfile.TemporaryDirectory() as tmp:
        title = write(Path(tmp), name, commit, parts, values)
        for args in (("init", "--quiet"), ("add", "--all", "--force"),
                     (*AUTHOR, "commit", "--quiet", "--message", title),
                     ("push", "--quiet", "--force", url, f"HEAD:refs/heads/{BRANCH}")):
            if subprocess.run(["git", "-C", tmp, *args], stdin=subprocess.DEVNULL,
                              env=dict(os.environ, GIT_TERMINAL_PROMPT="0")).returncode:
                return False
    return True


def actions_page(url):
    """The page that lists the results, or the branch name if url is not GitHub."""
    repo = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", url)
    return (f"https://github.com/{repo[1]}/actions?query=branch%3A{BRANCH}" if repo
            else f"branch {BRANCH}")


def _without_private(log, values):
    """The masked log, or a note in its place if masking did not catch everything."""
    log = redact.mask(log, values)
    left = redact.leftovers(log, values)
    if left:
        return ("This log is not shown, because it still holds private values: "
                f"{', '.join(left)}.\nRead it on the PC, in the archive.\n")
    return log.rstrip("\n") + "\n"  # show.sh needs a whole last line


def _read(path):
    return path.read_text(errors="replace") if path.is_file() else f"({path.name} is missing)\n"
