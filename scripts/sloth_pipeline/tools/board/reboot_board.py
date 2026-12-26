"""Rebooting the board."""

from sloth_pipeline.tools.board import ssh


def reboot_board(board):
    try:
        ssh.try_to_run_on_board(board, "systemctl --no-block reboot")
    except ssh.BoardUnreachable:
        pass  # The connection may end before ssh gets the exit status.
