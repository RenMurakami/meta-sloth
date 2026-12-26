"""Gate 2: is the running board healthy?  (Gate 4 asks the same after a reboot.)"""

from sloth_pipeline.steps.step5_gate2.parse_check_output import find_failures, shorten_report
from sloth_pipeline.steps.step5_gate2.run_checks_on_board import run_checks_on_board
from sloth_pipeline.steps.step5_gate2.save_gate_result import save_gate_result


def run_gate2(address, archive_dir, now, gate=2):
    """Check the build the board runs, and save the result.  True if it passed.

    now is the board's state, from read_board_state().
    """
    build_id = now.get("SLOTH_BUILD_ID", "unknown")
    image = now.get("IMAGE_BASENAME", "unknown")
    print(f"Gate {gate}: {image} {build_id}")
    text = run_checks_on_board(address, now.get("BOOT_ID"))
    failed = find_failures(text)
    result = "FAIL" if failed else "PASS"
    print(shorten_report(text), end="")
    print(f"  => {result} ({len(failed)} FAIL)")
    saved = save_gate_result(archive_dir, build_id, image, text, failed, gate)
    print(f"\nsloth-pipeline: {build_id}: Gate {gate} {result}  -> "
          + (str(saved) if saved else "not saved: this build is not in the archive"))
    return not failed
