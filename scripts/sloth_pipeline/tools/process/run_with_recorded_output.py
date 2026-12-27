"""Running a program whose output is needed twice: on the screen and later."""

import subprocess
import sys


def run_with_recorded_output(command, record, env, cwd=None, stop_note=""):
    """Run a command, show its output and give each line to record().

    Returns the exit status, or 130 after Ctrl-C; then stop_note is shown, and
    the program gets the time to clean up.
    """
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace") as proc:
        try:
            _show(proc.stdout, record)
            return proc.wait()
        except KeyboardInterrupt:
            # The program got the Ctrl-C too.  Go on reading, or it could not end.
            if stop_note:
                print(stop_note, file=sys.stderr)
            _show(proc.stdout, record)
            proc.wait()
            return 130


def _show(stream, record):
    for line in stream:
        sys.stdout.write(line)
        sys.stdout.flush()
        record(line)
