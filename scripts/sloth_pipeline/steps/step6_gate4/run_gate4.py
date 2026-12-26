"""Gate 4: is the board still healthy after an ordinary reboot?

The first boot after an update is special: UEFI installs the firmware capsule
and the rootfs is new.  The boots after it are the ones the product does every day.
"""

from sloth_pipeline.steps.step5_gate2.run_gate2 import run_gate2
from sloth_pipeline.steps.step5_gate2.save_gate_result import save_gate_result
from sloth_pipeline.tools.board.reboot_board import reboot_board
from sloth_pipeline.tools.board.wait_for_healthy_boot import (
    find_boot_problem, wait_for_healthy_boot)


def run_gate4(address, archive_dir, before):
    """Reboot into the same build and check it.

    Return (passed, state after the reboot); the state is None if the board
    did not come back.
    """
    build_id, image = before.get("SLOTH_BUILD_ID", "unknown"), before.get("IMAGE_BASENAME")
    print(f"Gate 4: {image} {build_id}: reboot")
    reboot_board(address)
    after = wait_for_healthy_boot(address, before["BOOT_ID"])
    problem = find_boot_problem(after, build_id, image)
    if not problem and after.get("SLOT") != before.get("SLOT"):
        problem = f"the board changed to slot {after.get('SLOT')}"
    if problem:
        save_gate_result(archive_dir, build_id, image, problem + "\n", [problem], gate=4)
        print(f"\nsloth-pipeline: {build_id}: Gate 4 FAIL: {problem}")
        return False, after
    return run_gate2(address, archive_dir, after, gate=4), after
