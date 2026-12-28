"""What the board says about itself: what it runs, what waits for the power-on, its log."""

from sloth_pipeline.common.parse_buildinfo import parse_buildinfo
from sloth_pipeline.tools.board import ssh

# Prints "NAME = value" lines, like /etc/buildinfo.  sloth-boot-ok makes
# /run/sloth-health-ok once the boot has passed the health gate.
_STATE_COMMAND = """\
echo "BOOT_ID = $(cat /proc/sys/kernel/random/boot_id)"
echo "SLOT = $(nvbootctrl -t rootfs get-current-slot)"
if [ -e /run/sloth-health-ok ]; then echo "HEALTH = ok"; else echo "HEALTH = no"; fi
cat /etc/buildinfo"""


def read_board_state(board, must_reach=True):
    """What the board runs now: BOOT_ID, SLOT, HEALTH and /etc/buildinfo."""
    run = ssh.run_on_board if must_reach else ssh.try_to_run_on_board
    _, text = run(board, _STATE_COMMAND)
    return parse_buildinfo(text.encode())


def has_passed_health_gate(state):
    """Is this boot healthy?  state: from read_board_state()."""
    return state.get("HEALTH") == "ok"


def is_update_written(board):
    """True once the board has written an update from hawkBit and waits for the power-on.

    sloth-ota-installed makes the file when the update is complete.
    """
    status, _ = ssh.try_to_run_on_board(board, "test -e /data/ota/installed-slot")
    return status == 0


def read_board_log(board):
    """The log of this boot and the state of the slots, as text."""
    command = ("nvbootctrl dump-slots-info; nvbootctrl -t rootfs dump-slots-info; "
               "systemctl --failed --no-pager; journalctl -b --no-pager")
    return ssh.try_to_run_on_board(board, command, timeout=120)[1]
