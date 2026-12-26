"""Waiting until the board has started the build that was delivered.

The board tells hawkBit after the first boot that passed its health gate, or
after it went back to the old build.
"""

import time

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.common.try_three_times import try_three_times
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.tools.archive.save_gate_result import save_gate_result
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitUnreachable
from sloth_pipeline.tools.hawkbit.read_update_state import (
    ASSIGNED, FETCHED, NOT_INSTALLED, NOT_STARTED, STARTED, read_update_state)

TIMEOUT = 60 * 60
POLL = 15
WAITING = {ASSIGNED: "waiting for the board to fetch it",
           FETCHED: "the board has fetched it; it starts at the next power-on"}


def wait_for_start(update, archive, build_id):
    """True if the board started it, False if it has not within an hour.  Stop if it failed."""
    print(f"Start: {build_id} on {update.target}, waiting up to {TIMEOUT // 60} minutes")
    deadline = time.monotonic() + TIMEOUT
    last = None
    while time.monotonic() < deadline:
        state, messages = try_three_times(lambda: read_update_state(update), HawkbitUnreachable)
        if state == STARTED:
            print("  the board has started it")
            return True
        if state not in WAITING:
            _stop(state, messages, archive, build_id)
        if state != last:
            print(f"  {WAITING[state]}")
            last = state
        time.sleep(POLL)
    return False


def _stop(state, messages, archive, build_id):
    if state == NOT_INSTALLED:
        stop_with_error("the board could not install it:\n  " + "\n  ".join(messages[-10:]))
    if state == NOT_STARTED:
        problem = "the board could not start it and went back to the old build by itself"
        # So that nothing delivers this build again.
        save_gate_result(archive, build_id, IMAGES["prod"], problem + "\n", [problem], gate=2)
        stop_with_error(problem)
    stop_with_error("it was cancelled in hawkBit, or another build was assigned")
