"""Could the rootfs in the .swu be read?  Says something only if not."""

from sloth_pipeline.steps.step3_gate1.check_results import FAIL
from sloth_pipeline.steps.step3_gate1.define_check import define_check


@define_check("rootfs archive")
def check_rootfs_is_readable(image):
    return (FAIL, image.package.rootfs_error) if image.package.rootfs_error else None
