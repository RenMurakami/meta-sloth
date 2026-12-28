"""Step 2: build it and keep the outputs.

`build` calls tools/container/run_kas_in_container and Gate 1 between its two entries.
"""

from .create_build_record import create_build_record
from .run_build_of_commit import run_build_of_commit
from .save_build_outputs import save_build_outputs

# The entries, in the order they are used.
__all__ = [
    "run_build_of_commit",  # `ci`: run the `build` of the commit itself
    "create_build_record",  # `build`: the ID, the directory and build.json
    "save_build_outputs",   # `build`: copy what the archive keeps
]
