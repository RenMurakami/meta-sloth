"""What the board runs now."""

from sloth_pipeline.common.parse_buildinfo import parse_buildinfo
from sloth_pipeline.tools.board import ssh

# Prints "NAME = value" lines, like /etc/buildinfo.  sloth-boot-ok makes
# /run/sloth-health-ok once the boot has passed the health gate.
STATE_COMMAND = """\
echo "BOOT_ID = $(cat /proc/sys/kernel/random/boot_id)"
echo "SLOT = $(nvbootctrl -t rootfs get-current-slot)"
if [ -e /run/sloth-health-ok ]; then echo "HEALTH = ok"; else echo "HEALTH = no"; fi
cat /etc/buildinfo"""


def read_board_state(board, must_reach=True):
    """What the board runs now: BOOT_ID, SLOT, HEALTH and /etc/buildinfo."""
    run = ssh.run_on_board if must_reach else ssh.try_to_run_on_board
    _, text = run(board, STATE_COMMAND)
    return parse_buildinfo(text.encode())
