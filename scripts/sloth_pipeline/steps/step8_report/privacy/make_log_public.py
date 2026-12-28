"""A log as it may be shown."""

from sloth_pipeline.steps.step8_report.privacy._find_unmasked_values import find_unmasked_values
from sloth_pipeline.steps.step8_report.privacy._mask_private_values import mask_private_values


def make_log_public(log, values):
    """The masked log, or a note in its place if masking did not catch everything."""
    log = mask_private_values(log, values)
    left = find_unmasked_values(log, values)
    if left:
        return ("This log is not shown, because it still holds private values: "
                f"{', '.join(left)}.\nRead it on the PC, in the archive.\n")
    return log.rstrip("\n") + "\n"  # the workflow needs a whole last line
