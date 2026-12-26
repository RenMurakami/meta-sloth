"""What the results of the gates make of a build.

These functions only change the record in memory; save_build_json() writes it.
"""

import datetime

# The status of an image.  scripts/README.md, "Gate 2", explains them.
CHECKED, VERIFIED, REJECTED, FAILED = "checked", "verified", "rejected", "failed"


def set_gate1_result(img, gate1):
    """Store the result of Gate 1 of an image, and its status.

    Gate 1 decides between checked and failed.  A status from the gates on the
    board stays, unless Gate 1 fails now.
    """
    img["gate1"] = gate1
    if gate1["verdict"] == "fail":
        img["status"] = FAILED
    elif img.get("status") in (None, FAILED):
        img["status"] = CHECKED


def set_board_gate_result(img, gate, failed):
    """Store the result of Gate 2 or 4 of an image, and its status.  failed: the FAIL lines."""
    img[f"gate{gate}"] = {
        "verdict": "fail" if failed else "pass",
        "checked": datetime.datetime.now().isoformat(timespec="seconds"),
        "failed": failed,
    }
    # A build that failed Gate 1 stays failed.
    if img.get("status") != FAILED:
        img["status"] = REJECTED if failed else VERIFIED


def set_build_status(record):
    """Set the status of the whole build from its images.  True if none failed."""
    good = all(img["status"] != FAILED for img in record["images"].values())
    record["status"] = CHECKED if good else FAILED
    return good
