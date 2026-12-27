"""The start of a build that was delivered: wait for it, then reach the board.

The board tells hawkBit after the first boot that passed its health gate, or
after it went back to the old build.
"""

import time

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.common.try_three_times import try_three_times
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.tools.archive.save_gate_result import save_boot_problem
from sloth_pipeline.tools.board.board_state import (
    has_passed_health_gate, is_update_written, read_board_state)
from sloth_pipeline.tools.board.ssh import BoardUnreachable
from sloth_pipeline.tools.board.wait_for_board import (
    find_boot_problem, wait_for_healthy_boot)
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitUnreachable
from sloth_pipeline.tools.hawkbit.read_update_state import (
    ASSIGNED, FETCHED, NOT_INSTALLED, NOT_STARTED, STARTED, read_update_state)

_TIMEOUT = 60 * 60
_POLL = 15


def wait_for_start(update, address, archive, build_id):
    """True if the board started it, False if it has not within an hour.  Stop if it failed."""
    print(f"Start: {build_id} on {update.target}, waiting up to {_TIMEOUT // 60} minutes")
    deadline = time.monotonic() + _TIMEOUT
    shown = set()
    while time.monotonic() < deadline:
        state, messages = try_three_times(lambda: read_update_state(update), HawkbitUnreachable)
        if state == STARTED:
            print("  the board has started it")
            return True
        if state not in (ASSIGNED, FETCHED):
            _stop(state, messages, archive, build_id)
        progress = _describe_progress(state, address)
        if progress not in shown:
            print(f"  {progress}")
            shown.add(progress)
        time.sleep(_POLL)
    return False


def connect_to_started_build(update, address, build_id):
    """The state of the board; stop unless it runs the build and is healthy."""
    state, _ = try_three_times(lambda: read_update_state(update), HawkbitUnreachable)
    if state != STARTED:  # another cd was faster
        stop_with_error("another build was assigned to the board")
    now = try_three_times(lambda: read_board_state(address, must_reach=False), BoardUnreachable)
    if not has_passed_health_gate(now):
        now = wait_for_healthy_boot(address, None)
    problem = find_boot_problem(now, build_id, IMAGES["prod"])
    if problem:
        stop_with_error(problem)
    print(f"  slot {now['SLOT']} runs it and passed the health gate")
    return now


def _describe_progress(state, address):
    """hawkBit knows that the board has asked for the update; the rest only the board knows."""
    if state == ASSIGNED:
        return "waiting for the board to fetch it"
    try:
        if is_update_written(address):
            return "written; now switch the board off and on once"
        return "the board is writing it; leave it switched on"
    except BoardUnreachable:
        return "the board does not answer: it is off, or it is starting"


def _stop(state, messages, archive, build_id):
    if state == NOT_INSTALLED:
        stop_with_error("the board could not install it:\n  " + "\n  ".join(messages[-10:]))
    if state == NOT_STARTED:
        problem = "the board could not start it and went back to the old build by itself"
        # So that nothing delivers this build again.
        save_boot_problem(archive, build_id, IMAGES["prod"], problem, gate=2)
        stop_with_error(problem)
    stop_with_error("it was cancelled in hawkBit, or another build was assigned")
