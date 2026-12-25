"""Running commands on the board over SSH."""

import subprocess

from .common import die

# BatchMode: fail instead of asking for a password.
SSH = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10")


def run(board, command, stdin=b"", timeout=60):
    """Run command on the board and return (exit status, output).

    stdin is what the command reads; it is empty by default, so a command
    never waits for the terminal.  ssh uses status 255 for its own errors, so
    255 means the board was not reached, and the pipeline stops.
    """
    try:
        p = subprocess.run([*SSH, board, command], input=stdin, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        die(f"no answer from the board within {timeout} s")
    text = p.stdout.decode(errors="replace")
    if p.returncode == 255:
        die("cannot reach the board (is SLOTH_BOARD right?): " + text.strip())
    return p.returncode, text
