"""Gate 4: is the board still healthy after an ordinary reboot?

The first boot after an update is special: UEFI installs the firmware capsule
and the rootfs is new.  The boots after it are the ones the product does every day.
"""

from sloth_pipeline.steps.step5_gate2.run_gate2 import run_gate2
from sloth_pipeline.tools.archive.save_gate_result import save_boot_problem
from sloth_pipeline.tools.board.reboot_board import reboot_into_build


def run_gate4(address, archive_dir, before):
    """Reboot into the same build and check it.

    Return (passed, state after the reboot); the state is None if the board
    did not come back.
    """
    build_id, image = before.get("SLOTH_BUILD_ID", "unknown"), before.get("IMAGE_BASENAME")
    print(f"Gate 4: {image} {build_id}: reboot")
    problem, after = reboot_into_build(address, build_id, image, before["BOOT_ID"])
    if not problem and after.get("SLOT") != before.get("SLOT"):
        problem = f"the board changed to slot {after.get('SLOT')}"
    if problem:
        save_boot_problem(archive_dir, build_id, image, problem, gate=4)
        print(f"\nsloth-pipeline: {build_id}: Gate 4 FAIL: {problem}")
        return False, after
    return run_gate2(address, archive_dir, after, gate=4), after
