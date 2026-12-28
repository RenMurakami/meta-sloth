"""Delivering a build through hawkBit, as the product gets its updates.

The board does the rest by itself: it writes the build into the slot that is not
running, starts it at the next power-on, and goes back if it does not start.
"""

from sloth_pipeline.common.try_three_times import try_three_times
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.steps.step4_install.find_swu import find_swu
from sloth_pipeline.tools.archive.read_checksum import read_checksum
from sloth_pipeline.tools.hawkbit.add_build_to_hawkbit import add_build_to_hawkbit
from sloth_pipeline.tools.hawkbit.assign_build_to_board import assign_build_to_board
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitUnreachable
from sloth_pipeline.tools.hawkbit.read_hawkbit_login import read_hawkbit_login
from sloth_pipeline.tools.hawkbit.read_update_state import HawkbitUpdate


def deliver_with_hawkbit(cfg, build_id):
    """Put sloth-image of a build into hawkBit and assign it to the board.

    What was done before a lost connection is not done twice.  Returns the
    HawkbitUpdate, to follow what the board does with it.
    """
    server, target = read_hawkbit_login(cfg.hawkbit_url, cfg.hawkbit_login), cfg.hawkbit_target
    swu, _ = find_swu(cfg.archive, build_id, "prod")
    sha256 = read_checksum(swu.parent, swu.name)

    def deliver():
        build = add_build_to_hawkbit(server, IMAGES["prod"], build_id, swu, sha256)
        return build, assign_build_to_board(server, build, target)

    print(f"Delivery: {IMAGES['prod']} {build_id} to {target}")
    build, new = try_three_times(deliver, HawkbitUnreachable)
    print("  assigned; it starts at the next power-on of the board" if new else
          "  it was assigned to the board before")
    return HawkbitUpdate(server, build, target)
