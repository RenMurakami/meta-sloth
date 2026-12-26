"""Telling hawkBit which build a board shall run."""

from urllib.parse import quote

from sloth_pipeline.tools.hawkbit.call_hawkbit import call_hawkbit


def assign_build_to_board(server, distribution_set, target):
    """True if this is new for the board, False if it was assigned before.

    target: the name of the board in hawkBit.  "forced" means that the board
    fetches it by itself; it still starts only at the next power-on.
    """
    call_hawkbit(server, "GET", f"targets/{quote(target)}")  # refused if there is none
    answer = call_hawkbit(server, "POST", f"distributionsets/{distribution_set}/assignedTargets",
                          [{"id": target, "type": "forced"}])
    return answer["assigned"] > 0
