"""sloth-pipeline deploy <ID>: install an archived build and run Gate 2 on it.

The .swu goes into the slot that is not running, so the build that runs now
stays on the board as the fallback.
"""

import json

from .. import board, gate2
from ..common import die
from ..config import IMAGES, Config

# From the reboot to a boot that passed the health gate.  A healthy build
# needs about two minutes.  A build that fails the gate is started three times
# before UEFI goes back to the other slot, and that has to fit in too.
BOOT_TIMEOUT = 15 * 60


def run(args):
    cfg = Config()
    address = cfg.need_board()
    image = IMAGES[args.image]
    swu, machine = _archived_swu(cfg.archive / args.id, args.id, args.image)
    before = board.state(address)
    _check_board(before, args.id, image, machine)

    old = f"{before['SLOTH_BUILD_ID']} ({before['IMAGE_BASENAME']})"
    print(f"Deploy: {image} {args.id}\n"
          f"  slot {before['SLOT']} runs {old} and stays as the fallback")
    installed, output = board.install(address, swu)
    if not installed:
        print("\n".join("  " + line for line in output.splitlines()[-5:]))
        print(f"\nsloth-pipeline: {args.id}: NOT installed.  The board still runs {old}.\n"
              "  Why: ssh $SLOTH_BOARD journalctl -b -u swupdate -n 30")
        return 1

    print("  installed; rebooting")
    board.reboot(address)
    after = board.wait_for_good_boot(address, before["BOOT_ID"], BOOT_TIMEOUT)
    problem = _boot_problem(after, args.id, image)
    if problem:
        gate2.record(cfg.archive / args.id, image, problem + "\n", [problem])
        print(f"\nsloth-pipeline: {args.id}: deploy FAIL: {problem}")
        return 1
    print(f"  slot {after['SLOT']} runs it and passed the health gate\n")
    return 0 if gate2.check(address, cfg.archive, args.id, image) else 1


def _archived_swu(build_dir, build_id, kind):
    """(path of the .swu, machine) of a build that passed Gate 1."""
    bj = build_dir / "build.json"
    if not bj.is_file():
        die(f"no build {build_id} in {build_dir.parent}")
    build = json.loads(bj.read_text())
    img = build.get("images", {}).get(kind)
    if not img:
        die(f"{build_id} has no {IMAGES[kind]}")
    if img["status"] == "failed":
        die(f"{IMAGES[kind]} of {build_id} failed Gate 1; it is not installed on a board")
    swu = build_dir / img.get("files", {}).get("swu", "missing.swu")
    if not swu.is_file():
        die(f"{swu} not found")
    return swu, build["machine"]


def _check_board(now, build_id, image, machine):
    """Stop unless the board can take this build and keep a good fallback."""
    if now.get("MACHINE") != machine:
        die(f"the board is a {now.get('MACHINE')}, the build is for {machine}")
    if now.get("SLOTH_BUILD_ID") == build_id and now.get("IMAGE_BASENAME") == image:
        die(f"the board already runs {image} {build_id}; use gate2 to check it")
    if now.get("HEALTH") != "ok":
        die("the running build has not passed its health gate, so it is no safe "
            "fallback.  Wait for the boot to finish, or repair the board first")


def _boot_problem(after, build_id, image):
    """Why the new build does not run, or None if it does."""
    if after is None:
        return f"no healthy boot within {BOOT_TIMEOUT // 60} minutes"
    if after.get("SLOTH_BUILD_ID") != build_id or after.get("IMAGE_BASENAME") != image:
        return (f"the board runs {after.get('SLOTH_BUILD_ID')} ({after.get('IMAGE_BASENAME')}) "
                "after the reboot, not the new build")
    return None
