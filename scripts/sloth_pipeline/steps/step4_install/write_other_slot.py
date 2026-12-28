"""Writing the build into the slot that is not running."""

from sloth_pipeline.tools.board.send_swu import send_swu


def write_other_slot(address, swu):
    """Send the .swu to SWUpdate on the board.  True if it was installed."""
    installed, output = send_swu(address, swu)
    if not installed:
        print("\n".join("  " + line for line in output.splitlines()[-5:]))
    return installed
