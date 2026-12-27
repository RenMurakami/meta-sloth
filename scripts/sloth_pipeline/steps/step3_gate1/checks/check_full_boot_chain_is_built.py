"""Is the full boot chain built?  With TEGRA_MINIMAL_BOOT the ESP archive is missing (F3)."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check("TEGRA_MINIMAL_BOOT (F3)")
def check_full_boot_chain_is_built(image):
    if image.settings_error:
        return None
    value = image.settings.get("TEGRA_MINIMAL_BOOT")
    return (PASS, "0") if value == "0" else (FAIL, f"{value}; must be 0")
