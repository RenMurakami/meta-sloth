"""What a report on GitHub consists of."""

from typing import NamedTuple

from sloth_pipeline.config.image_names import IMAGES

# The parts a report can have.  Each one is a step of workflows/<kind>-log.yml.
TITLES = {"build": "Build",
          **{f"gate1-{kind}": f"Gate 1: {image}" for kind, image in IMAGES.items()},
          "delivery": "Delivery to hawkBit", "start": "Start on the board",
          "gate2": "Gate 2: the running board", "gate4": "Gate 4: after one more reboot",
          "rollback": "Rollback to the old build"}
# The states of a commit on GitHub, in the words of the title.
_STATES = {"success": "PASS", "failure": "FAIL", "pending": "delivered, waiting for the board"}


class _Report(NamedTuple):
    """A result of CI or CD.  make_report() fills it."""
    kind: str       # "ci" or "cd": the workflow that shows it
    name: str       # the build ID, if there is one
    commit: str     # of the workspace; it gets the check mark
    parts: dict     # {part: (passed, log)}
    state: str      # one of _STATES

    @property
    def title(self):
        return f"{self.name}: {_STATES[self.state]}"

    @property
    def branch(self):
        """Holds one commit, the newest report.  The Actions page keeps the older ones."""
        return f"{self.kind}-log"


def make_report(kind, name, commit, parts, finished=True):
    """finished: False if more is to come although all parts have passed."""
    if not all(passed for passed, _ in parts.values()):
        state = "failure"
    else:
        state = "success" if finished else "pending"
    return _Report(kind, name, commit, parts, state)
