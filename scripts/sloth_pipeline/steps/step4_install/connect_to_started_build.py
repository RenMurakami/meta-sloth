"""Reaching the board after it started a build from hawkBit."""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.common.try_three_times import try_three_times
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.tools.board.board_state import has_passed_health_gate, read_board_state
from sloth_pipeline.tools.board.ssh import BoardUnreachable
from sloth_pipeline.tools.board.wait_for_healthy_boot import (
    find_boot_problem, wait_for_healthy_boot)
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitUnreachable
from sloth_pipeline.tools.hawkbit.read_update_state import STARTED, read_update_state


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
