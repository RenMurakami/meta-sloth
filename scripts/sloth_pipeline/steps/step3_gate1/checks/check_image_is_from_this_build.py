"""Is this the image that was just built?"""

from sloth_pipeline.common.parse_buildinfo import parse_buildinfo
from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_BUILDINFO = "etc/buildinfo"


@define_check("build ID", reads=[_BUILDINFO])
def check_image_is_from_this_build(image):
    data = image.content(_BUILDINFO)
    if not data:
        return FAIL, "/etc/buildinfo missing"
    info = parse_buildinfo(data)
    got = [info.get(k) for k in ("SLOTH_BUILD_ID", "IMAGE_BASENAME", "MACHINE")]
    want = [image.expected.id, image.expected.image, image.expected.machine]
    if got != want:
        return FAIL, (f"rootfs says {' / '.join(str(x) for x in got)}"
                      "; this is not the image just built")
    return PASS, " / ".join(want)
