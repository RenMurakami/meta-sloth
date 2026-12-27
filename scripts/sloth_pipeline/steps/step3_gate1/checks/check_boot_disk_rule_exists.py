"""Is the rule there that names the partitions of the boot disk (F4)?"""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

# usrmerge puts /lib under /usr/lib.
_BOOT_DISK_RULE = ("usr/lib/udev/rules.d/61-sloth-bootdisk.rules",
                   "lib/udev/rules.d/61-sloth-bootdisk.rules")


@define_check("boot-disk links (F4)", exists=_BOOT_DISK_RULE)
def check_boot_disk_rule_exists(image):
    if not image.has(*_BOOT_DISK_RULE):
        return FAIL, "61-sloth-bootdisk.rules missing"
    return PASS, "61-sloth-bootdisk.rules"
