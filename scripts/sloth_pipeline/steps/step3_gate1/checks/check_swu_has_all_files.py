"""Is every file in the .swu that SWUpdate installs?"""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check(".swu contents")
def check_swu_has_all_files(image):
    # The ESP archive is only there with TEGRA_MINIMAL_BOOT = "0" (F3).
    required = ("sw-description", image.expected.rootfs_name, "tegra-bl.cap",
                "tegra-swupdate-script.lua", f"tegra-espimage-{image.expected.machine}.tar.gz")
    missing = [name for name in required if name not in image.package.members]
    if missing:
        return FAIL, "missing: " + ", ".join(missing)
    return PASS, "rootfs, capsule, ESP (L4TLauncher), Lua script"
