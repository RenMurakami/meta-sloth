"""sloth-pipeline rollback: go back to the build in the other slot.

deploy does the same when a gate fails.  To install an older build that is no
longer on the board, use deploy with its ID.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step7_rollback.go_back_to_other_slot import go_back_to_other_slot
from sloth_pipeline.tools.board.read_board_state import read_board_state


@define_command("rollback", "save the board's log and go back to the other slot")
def rollback_command(args):
    cfg = Settings()
    address = cfg.need_board()
    now = read_board_state(address)
    if now.get("SLOT") not in ("0", "1"):
        stop_with_error(f"cannot tell which slot the board runs: {now.get('SLOT')}")
    return 0 if go_back_to_other_slot(address, cfg.archive, now) else 1
