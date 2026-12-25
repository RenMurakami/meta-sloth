"""sloth-pipeline check <ID>: run Gate 1 again on an archived build.

Useful after Gate 1 itself changed.  It rewrites gate1-<kind>.txt and the
Gate 1 part of build.json; the build is not touched.
"""

import json

from .. import archive, gate1
from ..common import die, write_json
from ..config import Config


def run(args):
    cfg = Config()
    d = cfg.archive / args.id
    bj = d / "build.json"
    if not bj.is_file():
        die(f"no build {args.id} in {cfg.archive}")
    record = json.loads(bj.read_text())
    if not record.get("images"):
        die(f"{args.id} has no images to check (status {record.get('status')})")

    all_pass = True
    for kind, img in record["images"].items():
        files = {k: d / v for k, v in img.get("files", {}).items()}
        if not all(k in files and files[k].exists() for k in ("swu", "manifest", "testdata")):
            results = gate1.failed_result("archived files",
                                          "swu, manifest or testdata.json missing")
        else:
            print(f"Gate 1: {img['image']}")
            results = gate1.check(files, {
                "id": record["id"], "kind": kind, "image": img["image"],
                "machine": record["machine"], "keys_file": cfg.keys,
                "pubkey_file": cfg.sign_pubkey,
                "prev": archive.previous_size(cfg.archive, kind, record["id"]),
            })
        img["gate1"] = gate1.record(kind, img["image"], results, d)
        # Gate 1 decides between checked and failed; a later status (from the
        # board gates) is kept unless Gate 1 now fails.
        if img["gate1"]["verdict"] == "fail":
            img["status"] = "failed"
        elif img.get("status") in (None, "failed", "checked"):
            img["status"] = "checked"
        all_pass &= img["gate1"]["verdict"] == "pass"

    if any(img["status"] == "failed" for img in record["images"].values()):
        record["status"] = "failed"
    elif record["status"] in ("failed", "checked"):
        record["status"] = "checked"
    write_json(bj, record)
    return 0 if all_pass else 1
