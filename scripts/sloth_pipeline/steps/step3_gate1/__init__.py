"""Step 3: Gate 1, the checks of the .swu on this PC.

run_gate1 calls _run_all_checks: _image_data reads all files first, then the checks in
checks/ judge what was read.  _check_results makes the report of what they found.
"""

from .run_gate1 import run_gate1

# The entry.
__all__ = [
    "run_gate1",  # check one image, print the report and save it
]
