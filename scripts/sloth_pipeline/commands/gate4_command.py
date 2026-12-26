"""sloth-pipeline gate4: reboot the board and repeat the checks of Gate 2.

It installs nothing.  deploy runs Gate 4 after Gate 2.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step6_gate4.run_gate4 import run_gate4
from sloth_pipeline.tools.board.read_board_state import read_board_state


@define_command("gate4", "reboot the board and check it again")
def gate4_command(args):
    cfg = Settings()
    address = cfg.need_board()
    now = read_board_state(address)
    if now.get("HEALTH") != "ok":
        stop_with_error("the running build has not passed its health gate.  "
                        "Wait for the boot to finish, or repair the board first")
    passed, _ = run_gate4(address, cfg.archive, now)
    return 0 if passed else 1
