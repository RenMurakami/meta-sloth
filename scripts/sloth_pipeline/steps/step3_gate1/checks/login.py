"""Who can log in to the board."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, INFO, PASS, WARN
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_SHADOW = "etc/shadow"
_AUTHORIZED_KEYS = "root/.ssh/authorized_keys"
_SSH_HARDENING = ("etc/ssh/sshd_config.d/10-sloth-hardening.conf",)


@define_check("root password", reads=[_SHADOW])
def check_root_password(image):
    """Does root have a password?

    With Tailscale the board is reachable from outside the LAN, so an empty one is
    never acceptable, not even on the dev image.
    """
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


@define_check("root authorized_keys", reads=[_AUTHORIZED_KEYS])
def check_ssh_keys(image):
    """Can we log in with our SSH key?"""
    if not image.has(_AUTHORIZED_KEYS):
        if image.expected.kind == "prod":
            return FAIL, "missing: the board would be unreachable"
        return WARN, "missing"
    mode = image.package.rootfs[_AUTHORIZED_KEYS]["mode"] & 0o777
    keys = image.content(_AUTHORIZED_KEYS).strip()
    if mode != 0o600:
        return FAIL, f"mode {mode:o}; sshd wants 600"
    if image.our_keys is not None and keys != image.our_keys.strip():
        return FAIL, f"differs from {image.expected.keys_file.name}"
    return PASS, f"{sum(bool(line.strip()) for line in keys.splitlines())} key(s), mode 600"


@define_check("sshd policy", exists=_SSH_HARDENING)
def check_sshd_policy(image):
    """Is SSH locked down?  Only sloth-image has to be."""
    if image.expected.kind != "prod":
        return INFO, "open login (bench image, by design)"
    if not image.has(*_SSH_HARDENING):
        return FAIL, "10-sloth-hardening.conf missing"
    return PASS, "keys only, password from LAN/tailnet (W3)"
