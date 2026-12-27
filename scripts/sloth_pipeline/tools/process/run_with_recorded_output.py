"""Running a program whose output is needed twice: on the screen and later."""

import subprocess
import sys


def run_with_recorded_output(command, env):
    """Run a command and show its output.  Returns (exit status, output); 130 after Ctrl-C."""
    proc = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace")
    output = []
    try:
        _show(proc.stdout, output)
        return proc.wait(), "".join(output)
    except KeyboardInterrupt:
        # The program got the Ctrl-C too; let it clean up.
        _show(proc.stdout, output)
        proc.wait()
        return 130, ""


def _show(stream, output):
    for line in stream:
        sys.stdout.write(line)
        sys.stdout.flush()
        output.append(line)
