"""Running the checks of scripts/board/sloth-target-check/ on the board."""

from sloth_pipeline.config.program_paths import SCRIPTS_DIR
from sloth_pipeline.steps.step5_gate2._parse_check_output import SUMMARY
from sloth_pipeline.tools.board import ssh
from sloth_pipeline.tools.board.wait_for_board import wait_for_connection

# One file per section; the numbers in the names give the order.
_SECTIONS = SCRIPTS_DIR / "board" / "sloth-target-check"
# /tmp on the board is RAM: nothing is left after a reboot.
_ON_BOARD = "/tmp/sloth-target-check.sh"
# When the connection is lost during the checks: how long to wait for it, and
# how many times to run the checks at most.  After a reboot of the board Tailscale
# has stalled for up to 8 minutes, although the board was healthy.
_RECONNECT_TIMEOUT = 15 * 60
_ATTEMPTS = 3


def run_checks_on_board(address, boot_id):
    """Send the script to the board, run it, return its output.

    A lost connection is no fault of the build by itself, so the checks start
    over once it is back.  A board that rebooted meanwhile fails: it crashed.
    """
    for _ in range(_ATTEMPTS):
        try:
            # The script is stored first and then run without stdin: with
            # `sh -s`, a command that reads stdin would eat the rest of it.
            return ssh.try_to_run_on_board(
                address, f"cat > {_ON_BOARD} && sh {_ON_BOARD} </dev/null",
                stdin=_join_check_files(), timeout=180)[1]
        except ssh.BoardUnreachable as e:
            print(f"  lost the connection: {e}\n"
                  f"  waiting up to {_RECONNECT_TIMEOUT // 60} minutes for it "
                  "(is Tailscale on this computer connected?)")
        now = wait_for_connection(address, _RECONNECT_TIMEOUT)
        if now is None:
            return _no_result("the board cannot be reached any more")
        if now.get("BOOT_ID") != boot_id:
            return _no_result("the board rebooted during the checks")
        print("  connected again, still the same boot: starting over")
    return _no_result(f"the connection was lost {_ATTEMPTS} times")


def _join_check_files():
    """The sections as one script."""
    return b"".join(path.read_bytes() for path in sorted(_SECTIONS.glob("*.sh")))


def _no_result(reason):
    """A report in the form of the script's output, for checks that did not end."""
    return f"FAIL  {reason}\n{SUMMARY} 1 FAIL\n"
