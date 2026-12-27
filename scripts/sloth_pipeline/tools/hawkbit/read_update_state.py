"""How far the board is with an update."""

from typing import NamedTuple
from urllib.parse import quote

from sloth_pipeline.tools.hawkbit.call_hawkbit import call_hawkbit
from sloth_pipeline.tools.hawkbit.read_hawkbit_login import HawkbitServer

# ASSIGNED: the board has not asked for it yet.  FETCHED: it has; it writes the
# update or waits for the next power-on.  The others are the end of an update.
ASSIGNED, FETCHED, STARTED = "assigned", "fetched", "started"
NOT_INSTALLED, NOT_STARTED, REPLACED = "not installed", "not started", "replaced"
# sloth-hawkbit on the board sends this with the result after a restart.  A
# failure without it comes from SWUpdate, before the restart.
_AFTER_RESTART = "Reported after the restart"


class HawkbitUpdate(NamedTuple):
    """A build that was assigned to a board."""
    server: HawkbitServer
    distribution_set: int
    target: str


def read_update_state(update):
    """(state, what the board wrote with it) of a HawkbitUpdate."""
    this_build = quote(f"distributionset.id=={update.distribution_set}")
    ours = _find_newest_action(update, f"&q={this_build}")
    if ours != _find_newest_action(update):
        return REPLACED, []
    if ours["status"] == "finished":
        return STARTED, []
    if ours["status"] == "error":
        notes = call_hawkbit(update.server, "GET", f"targets/{quote(update.target)}/actions/"
                             f"{ours['id']}/status?sort=id:DESC&limit=1")["content"]
        messages = notes[0]["messages"] if notes else []
        return (NOT_STARTED if _AFTER_RESTART in messages else NOT_INSTALLED), messages
    if ours["type"] == "cancel":
        return REPLACED, []
    return (ASSIGNED if ours["status"] == "running" else FETCHED), []


def _find_newest_action(update, query=""):
    """What hawkBit calls an action is one assignment of a build to a board."""
    actions = call_hawkbit(update.server, "GET", f"targets/{quote(update.target)}/actions"
                           f"?sort=id:DESC&limit=1{query}")["content"]
    return actions[0] if actions else None
