"""Running a command on the board.  Everything else in this folder goes through here."""

import subprocess

from sloth_pipeline.common.stop_with_error import stop_with_error

# BatchMode: fail instead of asking for a password.  ServerAlive*: give up
# after a minute when the board disappears in the middle of a command.
SSH = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
       "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4")


class BoardUnreachable(Exception):
    """SSH could not reach the board, or lost it."""


def try_to_run_on_board(board, command, stdin=b"", timeout=60):
    """Run command on the board and return (exit status, output).

    stdin is what the command reads; it is empty by default, so a command
    never waits for the terminal.  ssh uses status 255 for its own errors, so
    255 means the board was not reached.
    """
    try:
        p = subprocess.run([*SSH, board, command], input=stdin, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        raise BoardUnreachable(f"no answer within {timeout} s") from None
    text = p.stdout.decode(errors="replace")
    if p.returncode == 255:
        # The last line is ssh's own message; the rest is the command's output.
        raise BoardUnreachable((text.strip().splitlines() or ["ssh failed"])[-1])
    return p.returncode, text


def run_on_board(board, command, stdin=b"", timeout=60):
    """try_to_run_on_board() for a board that has to be there: stop if it is not."""
    try:
        return try_to_run_on_board(board, command, stdin, timeout)
    except BoardUnreachable as e:
        stop_with_error(f"cannot reach the board (is SLOTH_BOARD right?): {e}")
