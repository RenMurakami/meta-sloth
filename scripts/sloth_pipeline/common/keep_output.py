"""Keeping what the program prints, for a report."""

import contextlib
import io
import sys


@contextlib.contextmanager
def keep_output():
    """with keep_output() as log: what is printed is shown, and log.getvalue() has it too."""
    log = io.StringIO()
    with contextlib.redirect_stdout(_Both(sys.stdout, log)), \
            contextlib.redirect_stderr(_Both(sys.stderr, log)):
        yield log


class _Both(io.TextIOBase):
    """Writes to the screen and to the log."""

    def __init__(self, screen, log):
        self._screen, self._log = screen, log

    def write(self, text):
        self._log.write(text)
        return self._screen.write(text)

    def flush(self):
        self._screen.flush()
