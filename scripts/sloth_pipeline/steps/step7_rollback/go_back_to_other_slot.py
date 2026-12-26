"""Going back to the build in the other slot."""

from sloth_pipeline.tools.archive.save_board_log import save_board_log
from sloth_pipeline.tools.board.read_board_log import read_board_log
from sloth_pipeline.tools.board.reboot_board import reboot_board
from sloth_pipeline.tools.board.ssh import BoardUnreachable
from sloth_pipeline.tools.board.switch_slot import switch_slot
from sloth_pipeline.tools.board.wait_for_healthy_boot import wait_for_healthy_boot


def go_back_to_other_slot(address, archive_dir, now):
    """Save the log of the running build, switch the slot, reboot.  True if it worked."""
    build_id, image = now.get("SLOTH_BUILD_ID", "unknown"), now.get("IMAGE_BASENAME")
    other = "1" if now["SLOT"] == "0" else "0"
    print(f"Rollback: from slot {now['SLOT']} ({image} {build_id}) to slot {other}")

    try:
        # The board keeps its log in RAM, so it is gone after the reboot.
        log = save_board_log(archive_dir, build_id, image, read_board_log(address))
        print(f"  log saved: {log}" if log else
              "  log not saved: this build is not in the archive")
        switched = switch_slot(address, other)
    except BoardUnreachable as e:
        print(f"\nsloth-pipeline: rollback FAIL: cannot reach the board ({e}).\n"
              f"It stays on {build_id}.  Once it answers: sloth-pipeline rollback")
        return False
    if not switched:
        print(f"\nsloth-pipeline: rollback FAIL: slot {other} cannot be started.  "
              f"The board still runs {build_id}")
        return False
    reboot_board(address)
    after = wait_for_healthy_boot(address, now["BOOT_ID"])
    if after is None or after.get("SLOT") != other:
        where = f"it runs slot {after.get('SLOT')}" if after else "no healthy boot in time"
        print(f"\nsloth-pipeline: rollback FAIL: {where}")
        return False
    print(f"\nsloth-pipeline: rollback done: slot {other} runs "
          f"{after.get('IMAGE_BASENAME')} {after.get('SLOTH_BUILD_ID')}")
    return True
