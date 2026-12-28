"""Step 4: put a build on the board and start it.

There are two ways.  `deploy` does it at once, over SSH; reboot_into_build in tools/board
then starts it.  `cd` does it like an update in the field: the folder delivery/.
"""

from .delivery.deliver_with_hawkbit import deliver_with_hawkbit
from .delivery.start import connect_to_started_build, wait_for_start
from .delivery.wait_for_ci_build import wait_for_ci_build
from .find_swu import find_swu
from .write_other_slot import write_other_slot

# The entries, in the order they are used.
__all__ = [
    "find_swu",                  # `deploy`: the .swu of a build that passed Gate 1
    "write_other_slot",          # `deploy`: write it into the slot that is not running
    "wait_for_ci_build",         # `cd`: the build to deliver
    "deliver_with_hawkbit",      # `cd`: assign it to the board
    "wait_for_start",            # `cd`: wait until the board has started it
    "connect_to_started_build",  # `cd`: reach the board, ready for Gate 2
]
