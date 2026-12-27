"""Is SSH locked down?  Only sloth-image has to be."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, INFO, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_SSH_HARDENING = ("etc/ssh/sshd_config.d/10-sloth-hardening.conf",)


@define_check("sshd policy", exists=_SSH_HARDENING)
def check_ssh_is_locked_down(image):
    if image.expected.kind != "prod":
        return INFO, "open login (bench image, by design)"
    if not image.has(*_SSH_HARDENING):
        return FAIL, "10-sloth-hardening.conf missing"
    return PASS, "keys only, password from LAN/tailnet (W3)"
