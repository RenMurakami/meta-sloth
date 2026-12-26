"""Keeping what the program prints, for a report."""

import contextlib
import io
import sys


@contextlib.contextmanager
def keep_output():
    """with keep_output() as log: what is printed is shown, and log.getvalue() has it too."""
    log, screen = io.StringIO(), sys.stdout

    class _Both(io.TextIOBase):
        def write(self, text):
            log.write(text)
            return screen.write(text)

        def flush(self):
            screen.flush()

    with contextlib.redirect_stdout(_Both()):
        yield log
