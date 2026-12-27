"""Does root have a password?

With Tailscale the board is reachable from outside the LAN, so an empty one is
never acceptable, not even on the dev image.
"""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS, WARN
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_SHADOW = "etc/shadow"


@define_check("root password", reads=[_SHADOW])
def check_root_has_password(image):
    return {
        "set": (PASS, "set (hash not shown)"),
        "locked": (WARN, "locked: key login only"),
        "empty": (FAIL, "EMPTY: anyone who reaches the board logs in as root"),
        "missing": (FAIL, "no root entry in /etc/shadow"),
    }[_read_root_password_state(image.content(_SHADOW) or b"")]


def _read_root_password_state(shadow):
    """'set', 'locked', 'empty' or 'missing'.  Never returns the hash."""
    for line in shadow.decode(errors="replace").splitlines():
        fields = line.split(":")
        if fields[0] == "root" and len(fields) > 1:
            pw = fields[1]
            if pw == "":
                return "empty"
            return "locked" if pw[0] in "!*" else "set"
    return "missing"
