"""Is the .swu made for our machine?"""

import re

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check("sw-description machine")
def check_swu_is_for_our_machine(image):
    machine = image.expected.machine
    if re.search(rf"^\s*{re.escape(machine)}\s*=\s*\{{", image.description, re.M):
        return PASS, machine
    return FAIL, f"not built for {machine}; SWUpdate on the board would refuse it"
