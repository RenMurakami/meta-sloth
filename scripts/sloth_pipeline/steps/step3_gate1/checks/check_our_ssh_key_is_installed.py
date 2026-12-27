"""Can we log in with our SSH key?"""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS, WARN
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_AUTHORIZED_KEYS = "root/.ssh/authorized_keys"


@define_check("root authorized_keys", reads=[_AUTHORIZED_KEYS])
def check_our_ssh_key_is_installed(image):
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
