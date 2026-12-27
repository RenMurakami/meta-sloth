"""Did the size jump?  Only a warning: that usually means a packaging mistake."""

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.steps.step3_gate1._check_results import INFO, PASS, WARN
from sloth_pipeline.steps.step3_gate1._define_check import define_check

# Warn when it grows or shrinks by more than this against the last build.
_SIZE_WARN = 0.15


@define_check(".swu size")
def compare_swu_size_with_last_build(image):
    if not image.expected.prev:
        return INFO, f"{bytes_to_readable(image.size)} (no earlier build to compare)"
    before, before_id = image.expected.prev
    change = image.size / before - 1
    sizes = f"{bytes_to_readable(before)} -> {bytes_to_readable(image.size)}"
    return (WARN if abs(change) > _SIZE_WARN else PASS,
            f"{sizes} ({change:+.0%}) since {before_id}")
