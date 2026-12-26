"""Which L4T is in the image?  Only tells, never fails."""

from sloth_pipeline.common.parse_buildinfo import parse_buildinfo
from sloth_pipeline.steps.step3_gate1.check_results import INFO
from sloth_pipeline.steps.step3_gate1.define_check import define_check

BUILDINFO = "etc/buildinfo"


@define_check("L4T version", reads=[BUILDINFO])
def show_l4t_version(image):
    data = image.content(BUILDINFO)
    if not data:
        return None
    return INFO, parse_buildinfo(data).get("L4T_VERSION") or "? (not in /etc/buildinfo)"
