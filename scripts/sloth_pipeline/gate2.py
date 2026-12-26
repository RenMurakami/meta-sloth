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


def check(address, archive, build_id, image, gate=2):
    """Check the build the board runs, and save the result.  True if it passed."""
    print(f"Gate {gate}: {image} {build_id}")
    text = run_checks(address)
    failed = failures(text)
    result = "FAIL" if failed else "PASS"
    print(short_report(text), end="")
    print(f"  => {result} ({len(failed)} FAIL)")
    saved = record(archive / build_id, image, text, failed, gate)
    print(f"\nsloth-pipeline: {build_id}: Gate {gate} {result}  -> "
          + (str(saved) if saved else "not saved: this build is not in the archive"))
    return not failed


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
