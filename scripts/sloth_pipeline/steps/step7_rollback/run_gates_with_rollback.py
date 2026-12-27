"""Both gates on a board that has just started a build; back to the old one if a gate fails."""

from sloth_pipeline.common.keep_output import keep_output
from sloth_pipeline.steps.step5_gate2.run_gate2 import run_gate2
from sloth_pipeline.steps.step6_gate4.run_gate4 import run_gate4
from sloth_pipeline.steps.step7_rollback.go_back_to_other_slot import go_back_to_other_slot


def run_gates_with_rollback(address, archive, now):
    """Run Gate 2, then Gate 4.  now is the board's state, from read_board_state().

    Return {part: (passed, log)}, as make_report() takes it.  The build is good
    if every part passed; a rollback comes only after a gate that failed.
    """
    slot, parts = now["SLOT"], {}
    print()
    with keep_output() as log:
        passed = run_gate2(address, archive, now)
    parts["gate2"] = (passed, log.getvalue())
    if passed:
        print()
        with keep_output() as log:
            passed, now = run_gate4(address, archive, now)
        parts["gate4"] = (passed, log.getvalue())
    # In the other slot already: the board went back by itself.
    if not passed and now and now.get("SLOT") == slot:
        print()
        with keep_output() as log:
            back = go_back_to_other_slot(address, archive, now)
        parts["rollback"] = (back, log.getvalue())
    return parts
