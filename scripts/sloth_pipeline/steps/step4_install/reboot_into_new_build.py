"""Starting the build that was installed."""

from sloth_pipeline.tools.board.reboot_board import reboot_board
from sloth_pipeline.tools.board.wait_for_healthy_boot import (
    find_boot_problem, wait_for_healthy_boot)


def reboot_into_new_build(address, build_id, image, before):
    """Reboot and wait for a healthy boot.

    before: the state of the board.  Returns (problem, state after the reboot);
    problem says why the board does not run the build, or is None.
    """
    reboot_board(address)
    after = wait_for_healthy_boot(address, before["BOOT_ID"])
    return find_boot_problem(after, build_id, image), after
