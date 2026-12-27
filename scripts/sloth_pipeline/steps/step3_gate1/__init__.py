"""Step 3: Gate 1, the checks of the .swu on this PC.

run_gate1 uses, in this order: _run_all_checks (_load_image_data reads the files,
then the checks in checks/ judge what was read), _format_report.
"""

from .run_gate1 import run_gate1

# The entry.
__all__ = [
    "run_gate1",  # check one image, print the report and save it
]
