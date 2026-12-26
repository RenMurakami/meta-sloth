"""sloth-pipeline gate4: reboot the board and repeat the checks of Gate 2.

The first boot after an update is special: UEFI installs the firmware capsule
and the rootfs is new.  The boots after it are the ones the product does every
day.  deploy runs Gate 4 after Gate 2.
"""

from .. import board, gate2
from ..common import die
from ..config import Config


def run(args):
    cfg = Config()
    address = cfg.need_board()
    now = board.state(address)
    if now.get("HEALTH") != "ok":
        die("the running build has not passed its health gate.  "
            "Wait for the boot to finish, or repair the board first")
    passed, _ = reboot_and_check(address, cfg.archive, now)
    return 0 if passed else 1


def reboot_and_check(address, archive, before):
    """Reboot into the same build and check it.

    Return (passed, state after the reboot); the state is None if the board
    did not come back.
    """
    build_id, image = before.get("SLOTH_BUILD_ID", "unknown"), before.get("IMAGE_BASENAME")
    print(f"Gate 4: {image} {build_id}: reboot")
    board.reboot(address)
    after = board.wait_for_good_boot(address, before["BOOT_ID"])
    problem = board.boot_problem(after, build_id, image)
    if not problem and after.get("SLOT") != before.get("SLOT"):
        problem = f"the board changed to slot {after.get('SLOT')}"
    if problem:
        gate2.record(archive / build_id, image, problem + "\n", [problem], gate=4)
        print(f"\nsloth-pipeline: {build_id}: Gate 4 FAIL: {problem}")
        return False, after
    return gate2.check(address, archive, build_id, image, gate=4), after
