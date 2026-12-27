"""Will UEFI accept the firmware capsule?  With another TNSPEC_MACHINE it does not (F2)."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_EXPECTED = "jetson-orin-nano-devkit-super"


@define_check("TNSPEC_MACHINE (F2)")
def check_uefi_will_accept_firmware(image):
    if image.settings_error:
        return None
    value = image.settings.get("TNSPEC_MACHINE")
    if value != _EXPECTED:
        return FAIL, f"{value}; UEFI would reject the capsule"
    return PASS, value
