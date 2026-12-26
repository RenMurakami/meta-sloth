"""sloth-pipeline rollback: go back to the build in the other slot.

deploy calls go_back() too, when Gate 2 fails.  To install an older build that
is no longer on the board, use deploy with its ID.
"""

from .. import archive, board
from ..common import die
from ..config import Config


def run(args):
    cfg = Config()
    address = cfg.need_board()
    now = board.state(address)
    if now.get("SLOT") not in ("0", "1"):
        die(f"cannot tell which slot the board runs: {now.get('SLOT')}")
    return 0 if go_back(address, cfg.archive, now) else 1


def go_back(address, archive_dir, now):
    """Save the log of the running build, switch the slot, reboot.  True if it worked."""
    build_id, image = now.get("SLOTH_BUILD_ID", "unknown"), now.get("IMAGE_BASENAME")
    other = "1" if now["SLOT"] == "0" else "0"
    print(f"Rollback: from slot {now['SLOT']} ({image} {build_id}) to slot {other}")

    try:
        # The board keeps its log in RAM, so it is gone after the reboot.
        log = archive.save_board_log(archive_dir, build_id, image, board.log(address))
        print(f"  log saved: {log}" if log else
              "  log not saved: this build is not in the archive")
        switched = board.switch_slot(address, other)
    except board.Unreachable as e:
        print(f"\nsloth-pipeline: rollback FAIL: cannot reach the board ({e}).\n"
              f"It stays on {build_id}.  Once it answers: sloth-pipeline rollback")
        return False
    if not switched:
        print(f"\nsloth-pipeline: rollback FAIL: slot {other} cannot be started.  "
              f"The board still runs {build_id}")
        return False
    board.reboot(address)
    after = board.wait_for_good_boot(address, now["BOOT_ID"])
    if after is None or after.get("SLOT") != other:
        where = f"it runs slot {after.get('SLOT')}" if after else "no healthy boot in time"
        print(f"\nsloth-pipeline: rollback FAIL: {where}")
        return False
    print(f"\nsloth-pipeline: rollback done: slot {other} runs "
          f"{after.get('IMAGE_BASENAME')} {after.get('SLOTH_BUILD_ID')}")
    return True
