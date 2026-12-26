"""sloth-pipeline gate2 [ID]: check the build that runs on the board now.

It installs nothing.  The result goes into the archive of the build that the
board runs: gate2-<kind>.txt and the "gate2" part of build.json.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step5_gate2.run_gate2 import run_gate2
from sloth_pipeline.tools.board.read_board_state import read_board_state


def add_gate2_arguments(parser):
    parser.add_argument("id", nargs="?", help="fail unless the board runs this build")


@define_command("gate2", "check the build that runs on the board now",
                arguments=add_gate2_arguments)
def gate2_command(args):
    cfg = Settings()
    address = cfg.need_board()
    now = read_board_state(address)
    build_id = now.get("SLOTH_BUILD_ID", "unknown")
    if args.id and args.id != build_id:
        print(f"sloth-pipeline: the board runs {build_id}, not {args.id}: Gate 2 FAIL")
        return 1
    return 0 if run_gate2(address, cfg.archive, now) else 1
