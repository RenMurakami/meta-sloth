"""sloth-pipeline ci [COMMIT]: build what was pushed, apart from the work in progress.

COMMIT is a commit or a branch of the workspace repository on GitHub.  It is
checked out in its own directory ($SLOTH_CI_DIR), with the meta-sloth commit it
records and every other layer at its pinned commit.  The `sloth-pipeline build`
of that commit then builds there and puts the result into the usual archive.
The logs, without private values, go to GitHub Actions (github.py).

The Git hook (hook.py) calls it with --background after a push.
"""

import datetime
import fcntl
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .. import archive, config, github, redact
from ..common import Stop, die
from ..repos import git

# Clones the layers itself, so nothing comes from the workspace of the user.
KAS_CONFIG = "meta-sloth/kas/sloth-orin-nano-fetch.yml:meta-sloth/kas/machine-nvme.yml"


def run(args):
    cfg = config.Config()
    ci_dir = Path(os.environ.get("SLOTH_CI_DIR", Path.home() / "sloth-ci")).resolve()
    if ci_dir == cfg.ws or cfg.ws in ci_dir.parents:
        die(f"SLOTH_CI_DIR = {ci_dir} is inside the workspace {cfg.ws}")
    wanted = args.commit or _current_branch(cfg.ws)
    if args.background:
        return _start_in_background(cfg, ci_dir, wanted)

    ci_dir.parent.mkdir(parents=True, exist_ok=True)
    cfg.build_dir.mkdir(parents=True, exist_ok=True)
    # One CI run at a time, and not next to a build in the workspace: two
    # builds at once need more memory than the PC has.
    locks = [_wait_for(ci_dir.with_name(ci_dir.name + ".lock"), "another CI run"),  # noqa: F841
             _wait_for(cfg.build_dir / ".sloth-pipeline.lock", "the build in the workspace")]

    commit = _find(cfg.ws, ci_dir, wanted)
    if args.once and (done := _ci_build_of(cfg, commit)):
        print(f"sloth-pipeline: CI has built workspace {commit[:7]} already: {done['id']}")
        return 0
    if args.log:
        os.truncate(args.log, 0)  # the run before has ended: its log makes room
    started = datetime.datetime.now().isoformat(timespec="seconds")
    try:
        _checkout(ci_dir, commit)
        _copy_secrets(cfg, ci_dir)
    except Stop as stop:
        _report(cfg, commit, started, 2, f"ERROR: {stop.msg}\n")
        raise
    meta_sloth = git(ci_dir / "meta-sloth", "rev-parse", "--short=7", "HEAD")
    print(f"sloth-pipeline: CI of workspace {commit[:7]}, meta-sloth {meta_sloth}"
          f"  (in {ci_dir})")

    # Settings for the workspace must not reach the build in ci_dir.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("SLOTH_") or k == "SLOTH_ARCHIVE"}
    env.update(SLOTH_WORKSPACE=str(ci_dir), SLOTH_KAS_CONFIG=KAS_CONFIG,
               SLOTH_KAS_WORK_DIR="kas-fetch")
    status, output = _build(ci_dir, env)
    if status == 130:  # stopped with Ctrl-C: no result to show
        return status
    _report(cfg, commit, started, status, output)
    return status


def _start_in_background(cfg, ci_dir, wanted):
    """Start this command again, apart from the terminal, and return at once."""
    log = ci_dir.with_name(ci_dir.name + ".log")
    ci_dir.parent.mkdir(parents=True, exist_ok=True)
    # Append: a run that waits for its turn must not damage the log of the one
    # before.  Nothing of ours stays open in it, or `git push` would not return.
    with open(log, "a") as out:
        proc = subprocess.Popen(
            [sys.executable, str(config.LAYER_DIR / "scripts" / "sloth-pipeline"), "ci", wanted,
             "--once", "--log", str(log)],
            cwd=cfg.ws, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
    url = git(cfg.ws, "remote", "get-url", "origin")
    print(f"sloth-pipeline: CI of {wanted} runs in the background (usually 6 to 10 minutes)\n"
          f"  result:  {github.actions_page(url)}\n"
          f"  watch:   tail -f {log}\n"
          f"  stop:    kill -INT -- -{proc.pid}")
    return 0


def _ci_build_of(cfg, commit):
    """build.json of the newest build that CI made of a workspace commit, or None."""
    return next((b for b in reversed(archive.load_builds(cfg.archive))
                 if b.get("kas_config") == KAS_CONFIG
                 and b["repos"].get("workspace", {}).get("commit") == commit), None)


def _current_branch(ws):
    """The branch of the workspace; stop if GitHub does not have all of its work."""
    branch = git(ws, "symbolic-ref", "--short", "HEAD")
    if not branch:
        die("the workspace is on no branch; name a commit: sloth-pipeline ci <commit>")
    missing = []
    changed = git(ws, "status", "--porcelain", "--untracked-files=no")
    if changed:
        names = [line.split(maxsplit=1)[1] for line in changed.splitlines()]
        missing.append(f"changes in {', '.join(names)} (not committed)")
    ahead = git(ws, "rev-list", "--count", f"origin/{branch}..HEAD")
    if ahead and ahead != "0":
        missing.append(f"{ahead} commit(s) (not pushed)")
    if missing:
        die(f"GitHub does not have this yet: {'; '.join(missing)}.\n"
            f"  CI builds only what is pushed.  Commit and push the workspace first, or\n"
            f"  build what GitHub has now:  sloth-pipeline ci {branch}")
    return branch


def _build(ci_dir, env):
    """Run the build and show its output; return (exit status, output)."""
    proc = subprocess.Popen(
        [sys.executable, str(ci_dir / "meta-sloth/scripts/sloth-pipeline"), "build"], env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    output = []
    try:
        _show(proc.stdout, output)
        return proc.wait(), "".join(output)
    except KeyboardInterrupt:
        # The build got the Ctrl-C too; let it stop the container.
        _show(proc.stdout, output)
        proc.wait()
        return 130, ""


def _show(stream, output):
    for line in stream:
        sys.stdout.write(line)
        sys.stdout.flush()
        output.append(line)


def _report(cfg, commit, started, status, output):
    """Send the result to GitHub.  A problem here does not change the result."""
    record = next((b for b in reversed(archive.load_builds(cfg.archive))
                   if b["started"] >= started
                   and b["repos"].get("workspace", {}).get("commit") == commit), None)
    if record:
        name = record["id"]
        parts = github.parts_of(record, cfg.archive / name)
    else:  # it stopped before it had an ID
        name = f"workspace {commit[:7]}"
        parts = {"build": (status == 0, output)}
    url = git(cfg.ws, "remote", "get-url", "origin")
    if github.send(url, name, commit, parts, redact.private_values(cfg)):
        print(f"sloth-pipeline: result on GitHub: {github.actions_page(url)}")
    else:
        print("sloth-pipeline: the result was not sent to GitHub (see the message of git above)."
              + (f"\n  Send it later:  sloth-pipeline report {name}" if record else ""))


def _wait_for(path, what):
    """Hold a lock file until the process ends; wait while somebody else has it."""
    lock = open(path, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"sloth-pipeline: waiting for {what} to finish ...")
        fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


def _find(ws, ci_dir, wanted):
    """The full hash of a commit or branch on GitHub.  Clones it into ci_dir first."""
    if not (ci_dir / ".git").exists():
        url = git(ws, "remote", "get-url", "origin")
        if not url:
            die(f"{ws} has no remote 'origin'")
        _git("clone", "--quiet", "--no-checkout", url, str(ci_dir))
    _git("-C", str(ci_dir), "fetch", "--quiet", "--prune", "origin")
    commit = (git(ci_dir, "rev-parse", "--verify", "--quiet", f"origin/{wanted}^{{commit}}")
              or git(ci_dir, "rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}"))
    if not commit:
        die(f"{wanted} is not on GitHub.  Push the workspace first")
    return commit


def _checkout(ci_dir, commit):
    """Put the files of the commit into ci_dir, with the submodules it records."""
    _git("-C", str(ci_dir), "checkout", "--quiet", "--force", "--detach", commit)
    _git("-C", str(ci_dir), "submodule", "--quiet", "sync")
    _git("-C", str(ci_dir), "submodule", "--quiet", "update", "--init", "--force",
         problem="Is the meta-sloth commit it records pushed?")


def _git(*args, problem=""):
    """Run git; stop with its message if it fails.  Never ask for a password."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if subprocess.run(["git", *args], env=env, stdin=subprocess.DEVNULL).returncode:
        die(f"git {next(a for a in args if a in ('clone', 'fetch', 'checkout', 'submodule'))} "
            f"failed.  {problem}".rstrip())


def _copy_secrets(cfg, ci_dir):
    """The files Git does not have.  Copied each time, so a new key is never missed."""
    for src, name in ((cfg.keys, config.DEFAULT_KEYS), (cfg.pwhash, config.DEFAULT_PWHASH),
                      (cfg.sign_key, config.DEFAULT_SIGN_KEY),
                      (cfg.sign_pubkey, config.DEFAULT_SIGN_PUBKEY)):
        if not src.is_file():
            die(f"{src} not found; see meta-sloth/README.md, 'Secrets for a build'")
        dst = ci_dir / name
        dst.touch(mode=0o600)
        dst.chmod(0o600)
        shutil.copyfile(src, dst)
