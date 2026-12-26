"""Will the board accept the next .swu?  SWUpdate compares its machine with this file."""

from sloth_pipeline.steps.step3_gate1.check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1.define_check import define_check

HWREVISION = "etc/hwrevision"


@define_check("hwrevision", reads=[HWREVISION])
def check_hwrevision_names_our_machine(image):
    machine = image.expected.machine
    if (image.content(HWREVISION) or b"").split()[:1] != [machine.encode()]:
        return FAIL, f"/etc/hwrevision does not name {machine}; later OTA updates would be refused"
    return PASS, f"{machine}: the next .swu will be accepted"
