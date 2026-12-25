"""Gate 2: the checks on the running board.

The checks themselves are in scripts/sloth-target-check.sh, which runs on the
board and prints one PASS, FAIL or INFO line per check.  This module sends it,
reads the result and decides.
"""

from . import board
from .config import LAYER_DIR

SCRIPT = LAYER_DIR / "scripts" / "sloth-target-check.sh"
# /tmp on the board is RAM: nothing is left after a reboot.
ON_BOARD = "/tmp/sloth-target-check.sh"
SUMMARY = "=== summary:"


def run_checks(address):
    """Send sloth-target-check.sh to the board, run it, return its output."""
    # The script is stored first and then run without stdin: with `sh -s`, a
    # command that reads stdin would eat the rest of the script.
    _, text = board.run(address, f"cat > {ON_BOARD} && sh {ON_BOARD} </dev/null",
                        stdin=SCRIPT.read_bytes(), timeout=180)
    return text


def failures(text):
    """The FAIL lines.  A script that did not reach its end is a failure too."""
    failed = [line[4:].strip() for line in text.splitlines() if line.startswith("FAIL")]
    if not any(line.startswith(SUMMARY) for line in text.splitlines()):
        failed.append("sloth-target-check.sh did not finish")
    return failed


def short_report(text):
    """The output without INFO lines, except those that explain a FAIL."""
    lines, after_fail = [], False
    for line in text.splitlines():
        if not line.startswith("INFO"):
            after_fail = line.startswith("FAIL")
        elif not after_fail:
            continue
        lines.append("  " + line)
    return "\n".join(lines) + "\n"
