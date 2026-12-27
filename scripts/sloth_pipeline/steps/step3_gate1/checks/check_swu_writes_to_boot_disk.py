"""Does the .swu find the two slots by the links of sloth-bootdisk?

By partition label it could write to another disk (F4).
"""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check("sw-description slots (F4)")
def check_swu_writes_to_boot_disk(image):
    if "by-partlabel" in image.description or "/dev/disk/sloth-boot/APP" not in image.description:
        return FAIL, "slots not taken from /dev/disk/sloth-boot (ROOTFS_DEVICE_PATH)"
    return PASS, "/dev/disk/sloth-boot/APP and APP_b"
