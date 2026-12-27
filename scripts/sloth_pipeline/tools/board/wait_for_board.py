"""Waiting for the board: after a lost connection, and for a boot that passed the health gate."""

import contextlib
import time

from sloth_pipeline.tools.board.board_state import has_passed_health_gate, read_board_state
from sloth_pipeline.tools.board.ssh import BoardUnreachable

# From a reboot to a boot that passed the health gate.  A healthy build needs
# about two minutes.  A build that fails the gate is started three times before
# UEFI goes back to the other slot, and that has to fit in too.
_BOOT_TIMEOUT = 15 * 60


def wait_for_connection(board, timeout, poll=5):
    """Wait until the board can be reached again; return its state.  None: timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with contextlib.suppress(BoardUnreachable):
            return read_board_state(board, must_reach=False)
        time.sleep(poll)
    return None


def wait_for_healthy_boot(board, old_boot_id, poll=10):
    """Wait for a new boot that has passed the health gate; return its state.

    A build that fails the gate reboots by itself until UEFI goes back to the
    other slot, so the state can be that of the old build.  None: timeout.
    """
    deadline = time.monotonic() + _BOOT_TIMEOUT
    last = None
    while time.monotonic() < deadline:
        try:
            now = read_board_state(board, must_reach=False)
            if now.get("BOOT_ID") in (None, old_boot_id):
                message = "waiting for the reboot"
            elif has_passed_health_gate(now):
                return now
            else:
                message = f"slot {now.get('SLOT')} is up, health gate not passed yet"
        except BoardUnreachable:
            message = "the board is down"
        if message != last:
            print(f"  {message}")
            last = message
        time.sleep(poll)
    return None


def find_boot_problem(after, build_id, image):
    """Why this build does not run after a reboot, or None if it does.

    after is what wait_for_healthy_boot() returned.
    """
    if after is None:
        return (f"no healthy boot within {_BOOT_TIMEOUT // 60} minutes "
                "(or the network to the board is down)")
    if after.get("SLOTH_BUILD_ID") != build_id or after.get("IMAGE_BASENAME") != image:
        return (f"the board runs {after.get('SLOTH_BUILD_ID')} ({after.get('IMAGE_BASENAME')}) "
                "after the reboot")
    return None
