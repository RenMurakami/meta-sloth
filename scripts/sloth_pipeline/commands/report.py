"""sloth-pipeline report <ID>: show the result of an archived build on GitHub Actions.

`ci` does this by itself.  This command sends a result again, for example after
the Internet was away, or shows with --preview what would be sent.
"""

import json
from pathlib import Path

from .. import github, redact
from ..common import die
from ..config import Config
from ..repos import git


def run(args):
    cfg = Config()
    directory = cfg.archive / args.id
    if not (directory / "build.json").is_file():
        die(f"no build {args.id} in {cfg.archive}")
    record = json.loads((directory / "build.json").read_text())
    changed = [name for name, state in record["repos"].items() if state["dirty"]]
    if changed:
        die(f"{args.id} was built with uncommitted changes in {', '.join(changed)}; "
            f"no commit on GitHub stands for it")
    commit = record["repos"]["workspace"]["commit"]
    parts = github.parts_of(record, directory)
    values = redact.private_values(cfg)

    if args.preview:
        dest = Path(args.preview)
        if dest.exists():
            die(f"{dest} exists already; name a new directory")
        dest.mkdir(parents=True)
        github.write(dest, args.id, commit, parts, values)
        print(f"sloth-pipeline: nothing sent; it would send the files in {dest}")
        return 0

    if not git(cfg.ws, "branch", "--remotes", "--contains", commit):
        die(f"workspace commit {commit[:7]} is not on GitHub.  Push the workspace first")
    url = git(cfg.ws, "remote", "get-url", "origin")
    if not github.send(url, args.id, commit, parts, values):
        print("sloth-pipeline: the result was not sent (see the message of git above)")
        return 1
    print(f"sloth-pipeline: result on GitHub: {github.actions_page(url)}")
    return 0
