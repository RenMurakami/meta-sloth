"""Rebooting the board."""

from sloth_pipeline.tools.board import ssh
from sloth_pipeline.tools.board.wait_for_healthy_boot import (
    find_boot_problem, wait_for_healthy_boot)


def reboot_board(board):
    try:
        ssh.try_to_run_on_board(board, "systemctl --no-block reboot")
    except ssh.BoardUnreachable:
        pass  # The connection may end before ssh gets the exit status.


def reboot_into_build(board, build_id, image, old_boot_id):
    """Reboot and wait for a healthy boot of this build.

    Returns (problem, state after the reboot).  problem says why the board does
    not run the build, or is None.
    """
    reboot_board(board)
    after = wait_for_healthy_boot(board, old_boot_id)
    return find_boot_problem(after, build_id, image), after
