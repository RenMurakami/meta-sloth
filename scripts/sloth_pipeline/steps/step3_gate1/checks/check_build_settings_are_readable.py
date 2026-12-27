"""Could the settings of the build be read?  Says something only if not."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check("build settings")
def check_build_settings_are_readable(image):
    error = image.settings_error
    return (FAIL, f"testdata.json unreadable: {error}") if error else None
