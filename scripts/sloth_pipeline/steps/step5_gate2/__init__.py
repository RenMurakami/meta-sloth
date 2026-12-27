"""Step 5: Gate 2, the checks on the running board.

run_gate2 uses, in this order: _run_checks_on_board, _parse_check_output.
"""

from .run_gate2 import run_gate2

# The entry.
__all__ = [
    "run_gate2",  # check the board and save the result
]
