"""Choosing the slot of the next boot."""

from sloth_pipeline.tools.board import ssh


def switch_slot(board, slot):
    """Make slot ("0" or "1") the one the next boot starts.  False if it cannot be.

    The firmware and the rootfs slot always change together: L4TLauncher
    takes the rootfs slot from the firmware's boot chain.
    """
    status, _ = ssh.try_to_run_on_board(board, "nvbootctrl -t rootfs dump-slots-info | "
                                   f"grep -q '^slot: {slot},.*status: normal' && "
                                   f"nvbootctrl set-active-boot-slot {slot}")
    return status == 0
