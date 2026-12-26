"""Gate 2: the checks on the running board.

The checks themselves are in scripts/sloth-target-check.sh, which runs on the
board and prints one PASS, FAIL or INFO line per check.  This module sends it,
reads the result, decides and writes the result into the archive.  Gate 4 runs
the same checks after one more reboot (commands/gate4.py).
"""

import datetime
import json

from . import board
from .common import write_json
from .config import IMAGES, LAYER_DIR

SCRIPT = LAYER_DIR / "scripts" / "sloth-target-check.sh"
# /tmp on the board is RAM: nothing is left after a reboot.
ON_BOARD = "/tmp/sloth-target-check.sh"
SUMMARY = "=== summary:"

# When the connection is lost during the checks: how long to wait for it, and
# how many times to run the checks at most.
RECONNECT_TIMEOUT = 5 * 60
ATTEMPTS = 3


def check(address, archive, now, gate=2):
    """Check the build the board runs, and save the result.  True if it passed.

    now is the board's state, from board.state().
    """
    build_id = now.get("SLOTH_BUILD_ID", "unknown")
    image = now.get("IMAGE_BASENAME", "unknown")
    print(f"Gate {gate}: {image} {build_id}")
    text = run_checks(address, now.get("BOOT_ID"))
    failed = failures(text)
    result = "FAIL" if failed else "PASS"
    print(short_report(text), end="")
    print(f"  => {result} ({len(failed)} FAIL)")
    saved = record(archive / build_id, image, text, failed, gate)
    print(f"\nsloth-pipeline: {build_id}: Gate {gate} {result}  -> "
          + (str(saved) if saved else "not saved: this build is not in the archive"))
    return not failed


def run_checks(address, boot_id):
    """Send sloth-target-check.sh to the board, run it, return its output.

    A lost connection is no fault of the build by itself, so the checks start
    over once it is back.  A board that rebooted meanwhile fails: it crashed.
    """
    for _ in range(ATTEMPTS):
        try:
            # The script is stored first and then run without stdin: with
            # `sh -s`, a command that reads stdin would eat the rest of it.
            return board.try_run(address, f"cat > {ON_BOARD} && sh {ON_BOARD} </dev/null",
                                 stdin=SCRIPT.read_bytes(), timeout=180)[1]
        except board.Unreachable as e:
            print(f"  lost the connection: {e}\n"
                  f"  waiting up to {RECONNECT_TIMEOUT // 60} minutes for it "
                  "(is Tailscale on this computer connected?)")
        now = board.wait_for_answer(address, RECONNECT_TIMEOUT)
        if now is None:
            return _no_result("the board cannot be reached any more")
        if now.get("BOOT_ID") != boot_id:
            return _no_result("the board rebooted during the checks")
        print("  connected again, still the same boot: starting over")
    return _no_result(f"the connection was lost {ATTEMPTS} times")


def _no_result(reason):
    """A report in the form of the script's output, for checks that did not end."""
    return f"FAIL  {reason}\n{SUMMARY} 1 FAIL\n"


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


def record(build_dir, image, text, failed, gate=2):
    """Write gate<N>-<kind>.txt and the "gate<N>" part of build.json.

    Return the path of the report, or None if the archive has no such build.
    """
    kind = next((k for k, name in IMAGES.items() if name == image), None)
    bj = build_dir / "build.json"
    build = json.loads(bj.read_text()) if bj.is_file() else {}
    img = build.get("images", {}).get(kind)
    if img is None:
        return None
    report = build_dir / f"gate{gate}-{kind}.txt"
    report.write_text(text)
    img[f"gate{gate}"] = {
        "verdict": "fail" if failed else "pass",
        "checked": datetime.datetime.now().isoformat(timespec="seconds"),
        "failed": failed,
    }
    # A build that failed Gate 1 stays failed.
    if img.get("status") != "failed":
        img["status"] = "rejected" if failed else "verified"
    write_json(bj, build)
    return report
