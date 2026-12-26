"""Is sloth-image free of the bench tools?  Only sloth-image-dev has them."""

from sloth_pipeline.steps.step3_gate1.check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1.define_check import define_check

BENCH_PACKAGES = ("gdb", "strace", "gst-perf", "gst-shark")


@define_check("no bench tools")
def check_no_bench_tools(image):
    if image.expected.kind != "prod":
        return None
    if image.packages_error:
        return FAIL, f"manifest unreadable: {image.packages_error}"
    bench = sorted(image.packages.intersection(BENCH_PACKAGES))
    if bench:
        return FAIL, "sloth-image ships " + ", ".join(bench)
    return PASS, ", ".join(BENCH_PACKAGES) + " absent"
