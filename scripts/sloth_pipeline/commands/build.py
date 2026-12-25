"""sloth-pipeline build: build the .swu of each image, run Gate 1, archive."""

import datetime
import fcntl
import time

from .. import archive, gate1, kas, repos
from ..common import copy_hashed, die, human, write_json
from ..config import IMAGES, Config

# Build outputs Gate 1 needs; without them an image cannot be checked.
REQUIRED = ("swu", "manifest", "testdata")
# Build outputs kept in the archive.  The rootfs tarball is inside the .swu;
# the tegraflash bundle (2.5 GB) only with --tegraflash.
ARCHIVED = ("swu", "manifest", "spdx", "testdata")


def run(args):
    cfg = Config(need_build=True)
    kinds = ["prod", "dev"] if args.image == "both" else [args.image]
    lock = _lock_build_dir(cfg)  # noqa: F841 - held until the process ends

    states = repos.workspace_states(cfg.ws)
    if "meta-sloth" not in states:
        die(f"{cfg.ws}/meta-sloth is not a git checkout")
    dirty = repos.is_dirty(states)

    started = datetime.datetime.now()
    build_id = archive.new_build_id(cfg.archive, started, states["meta-sloth"]["short"], dirty)
    stage = archive.stage_dir(cfg.archive, build_id)
    saved = repos.save_all_dirty(cfg.ws, states, stage)

    record = {
        "format": archive.ARCHIVE_FORMAT,
        "id": build_id,
        "status": "building",
        "started": started.isoformat(timespec="seconds"),
        "machine": cfg.machine,
        "kas_config": cfg.kas_config,
        "docker_image": {"name": cfg.docker_image, "id": kas.docker_image_id(cfg)},
        "repos": states,
        "dirty_state_files": saved,
        "images": {},
    }
    write_json(stage / "build.json", record)

    print(f"sloth-pipeline: build {build_id}  ({', '.join(IMAGES[k] for k in kinds)})")
    if dirty:
        print("  uncommitted changes are built; saved as " + ", ".join(saved))
    t0 = time.monotonic()
    rc = kas.run_kas(cfg, build_id, [f"{IMAGES[k]}-swupdate" for k in kinds], stage / "build.log")
    record["kas_exit"] = rc
    record["build_seconds"] = round(time.monotonic() - t0)

    if rc != 0:
        record["status"] = "failed"
        record["failure"] = f"kas exited with {rc}; see build.log"
        _finish(record, stage, cfg, build_id)
        print(f"\nsloth-pipeline: {build_id}: build FAILED (kas exit {rc}). "
              f"Log: {cfg.archive / build_id / 'build.log'}")
        return 1

    sums = []
    for kind in kinds:
        record["images"][kind] = _check_and_archive(cfg, build_id, kind, stage, sums,
                                                   args.tegraflash)
    (stage / "SHA256SUMS").write_text("\n".join(sums) + "\n")

    all_pass = all(img["status"] == "checked" for img in record["images"].values())
    record["status"] = "checked" if all_pass else "failed"
    _finish(record, stage, cfg, build_id)
    print(f"\nsloth-pipeline: {build_id}: Gate 1 {'PASS' if all_pass else 'FAIL'}"
          f"  -> {cfg.archive / build_id}")
    return 0 if all_pass else 1


def _lock_build_dir(cfg):
    """One pipeline build per build directory at a time."""
    cfg.build_dir.mkdir(parents=True, exist_ok=True)
    lock = open(cfg.build_dir / ".sloth-pipeline.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        die(f"another sloth-pipeline build is using {cfg.build_dir}")
    return lock


def _check_and_archive(cfg, build_id, kind, stage, sums, tegraflash):
    """Gate 1 for one image, then copy its outputs into the stage directory."""
    image = IMAGES[kind]
    src = kas.build_outputs(cfg, image)
    img = {"image": image}

    missing = [k for k in REQUIRED if not src[k].exists()]
    if missing:
        results = gate1.failed_result(
            "build outputs", "missing in the deploy directory: " + ", ".join(missing))
    else:
        print(f"\nGate 1: {image}")
        results = gate1.check(src, {
            "id": build_id, "kind": kind, "image": image, "machine": cfg.machine,
            "keys_file": cfg.keys, "pubkey_file": cfg.sign_pubkey, "prev": archive.previous_size(cfg.archive, kind, build_id),
        })
    img["gate1"] = gate1.record(kind, image, results, stage)
    img["status"] = "checked" if img["gate1"]["verdict"] == "pass" else "failed"

    img["files"] = {}
    for key in ARCHIVED + (("tegraflash",) if tegraflash else ()):
        if not src[key].exists():
            continue
        dst = stage / src[key].name
        print(f"  archiving {dst.name} ({human(src[key].stat().st_size)})", flush=True)
        sums.append(f"{copy_hashed(src[key], dst)}  {dst.name}")
        img["files"][key] = dst.name
    if "swu" in img["files"]:
        img["swu_size"] = (stage / img["files"]["swu"]).stat().st_size
    if src["tegraflash"].exists():
        img["tegraflash_source"] = str(src["tegraflash"].resolve())
    return img


def _finish(record, stage, cfg, build_id):
    record["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    write_json(stage / "build.json", record)
    archive.publish(stage, cfg.archive, build_id)
