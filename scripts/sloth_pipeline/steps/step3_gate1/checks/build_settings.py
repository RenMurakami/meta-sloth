"""The settings the image was built with, from testdata.json."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_TNSPEC_MACHINE = "jetson-orin-nano-devkit-super"


@define_check("build settings")
def check_build_settings(image):
    """Could they be read?  Says something only if not."""
    error = image.settings_error
    return (FAIL, f"testdata.json unreadable: {error}") if error else None


@define_check("TNSPEC_MACHINE (F2)")
def check_tnspec_machine(image):
    """Will UEFI accept the firmware capsule?  With another TNSPEC_MACHINE it does not (F2)."""
    if image.settings_error:
        return None
    value = image.settings.get("TNSPEC_MACHINE")
    if value != _TNSPEC_MACHINE:
        return FAIL, f"{value}; UEFI would reject the capsule"
    return PASS, value


@define_check("TEGRA_MINIMAL_BOOT (F3)")
def check_minimal_boot(image):
    """Is the full boot chain built?  With TEGRA_MINIMAL_BOOT the ESP archive is missing (F3)."""
    if image.settings_error:
        return None
    value = image.settings.get("TEGRA_MINIMAL_BOOT")
    return (PASS, "0") if value == "0" else (FAIL, f"{value}; must be 0")
