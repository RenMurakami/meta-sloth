"""The log of the board."""

from sloth_pipeline.tools.board import ssh


def read_board_log(board):
    """The log of this boot and the state of the slots, as text."""
    command = ("nvbootctrl dump-slots-info; nvbootctrl -t rootfs dump-slots-info; "
               "systemctl --failed --no-pager; journalctl -b --no-pager")
    return ssh.try_to_run_on_board(board, command, timeout=120)[1]
