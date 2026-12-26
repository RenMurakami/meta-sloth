"""Waiting for a lost connection."""

import contextlib
import time

from sloth_pipeline.tools.board.read_board_state import read_board_state
from sloth_pipeline.tools.board.ssh import BoardUnreachable


def wait_for_connection(board, timeout, poll=5):
    """Wait until the board can be reached again; return its state.  None: timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with contextlib.suppress(BoardUnreachable):
            return read_board_state(board, must_reach=False)
        time.sleep(poll)
    return None
