"""Step 7: go back to the build in the other slot."""

from .go_back_to_other_slot import go_back_to_other_slot
from .run_gates_with_rollback import run_gates_with_rollback

# The entries, in the order they are used.
__all__ = [
    "run_gates_with_rollback",  # `deploy`, `cd`: steps 5 and 6, and back if one fails
    "go_back_to_other_slot",    # `rollback`: back at once
]
