"""Another sloth-pipeline that goes on after this one, for the Git hook."""

import contextlib
import subprocess
import sys
from pathlib import Path

from sloth_pipeline.config.program_paths import PROGRAM


def find_background_run(arguments, log):
    """The process ID of a run with these arguments that is at work now, or None."""
    # Linux lists the processes in /proc.  Nothing is left there after a crash, as it
    # would be in a file of our own.  Another Python may have started it.
    wanted = _make_command(arguments, log)[1:]
    for path in Path("/proc").glob("[0-9]*/cmdline"):
        with contextlib.suppress(OSError):  # it has just ended
            if path.read_text(errors="replace").rstrip("\0").split("\0")[1:] == wanted:
                return int(path.parent.name)
    return None


def start_background_run(ws, arguments, log):
    """Run `sloth-pipeline ARGUMENTS` apart from the terminal; return its process ID at once."""
    # Append: a run that waits for its turn must not damage the log of the one
    # before.  Nothing of ours stays open in it, or `git push` would not return.
    with open(log, "a") as out:
        return subprocess.Popen(_make_command(arguments, log), cwd=ws, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=out, start_new_session=True).pid


def _make_command(arguments, log):
    return [sys.executable, str(PROGRAM), *arguments, "--log", str(log)]
