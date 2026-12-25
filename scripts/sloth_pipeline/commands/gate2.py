"""sloth-pipeline gate2 [ID]: check the build that runs on the board now.

It installs nothing.  The result goes into the archive of the build that the
board runs: gate2-<kind>.txt and the "gate2" part of build.json.
"""

from .. import board, gate2
from ..config import Config


def run(args):
    cfg = Config()
    address = cfg.need_board()
    now = board.state(address)
    build_id = now.get("SLOTH_BUILD_ID", "unknown")
    if args.id and args.id != build_id:
        print(f"sloth-pipeline: the board runs {build_id}, not {args.id}: Gate 2 FAIL")
        return 1
    passed = gate2.check(address, cfg.archive, build_id, now.get("IMAGE_BASENAME", "unknown"))
    return 0 if passed else 1
