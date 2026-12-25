"""sloth-pipeline gate2 [ID]: check the build that runs on the board now.

It installs nothing.  The result goes into the archive of the build that the
board runs: gate2-<kind>.txt and the "gate2" part of build.json.
"""

import datetime
import json

from .. import board, gate2
from ..common import write_json
from ..config import IMAGES, Config
from ..gate1 import parse_buildinfo


def run(args):
    cfg = Config()
    address = cfg.need_board()

    _, text = board.run(address, "cat /etc/buildinfo")
    info = parse_buildinfo(text.encode())
    build_id = info.get("SLOTH_BUILD_ID", "unknown")
    image = info.get("IMAGE_BASENAME", "unknown")
    if args.id and args.id != build_id:
        print(f"sloth-pipeline: the board runs {build_id}, not {args.id}: Gate 2 FAIL")
        return 1

    print(f"Gate 2: {image} {build_id}")
    text = gate2.run_checks(address)
    failed = gate2.failures(text)
    verdict = "fail" if failed else "pass"
    print(gate2.short_report(text), end="")
    print(f"  => {verdict.upper()} ({len(failed)} FAIL)")

    saved = _save(cfg.archive / build_id, image, text, failed, verdict)
    print(f"\nsloth-pipeline: {build_id}: Gate 2 {verdict.upper()}  -> "
          + (str(saved) if saved else "not saved: this build is not in the archive"))
    return 1 if failed else 0


def _save(build_dir, image, text, failed, verdict):
    """Write the result into the build's archive; None if it is not there."""
    kind = next((k for k, name in IMAGES.items() if name == image), None)
    bj = build_dir / "build.json"
    record = json.loads(bj.read_text()) if bj.is_file() else {}
    img = record.get("images", {}).get(kind)
    if img is None:
        return None
    report = build_dir / f"gate2-{kind}.txt"
    report.write_text(text)
    img["gate2"] = {
        "verdict": verdict,
        "checked": datetime.datetime.now().isoformat(timespec="seconds"),
        "failed": failed,
    }
    # A build that failed Gate 1 stays failed.
    if img.get("status") != "failed":
        img["status"] = "rejected" if failed else "verified"
    write_json(bj, record)
    return report
