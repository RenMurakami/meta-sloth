"""Stopping with a message."""

import sys


class StopWithError(SystemExit):
    """What stop_with_error() raises: exit status 2, with the message in msg."""

    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg

    def __str__(self):
        return self.msg


def stop_with_error(msg):
    """Stop with a configuration or usage error (exit status 2)."""
    print(f"sloth-pipeline: {msg}", file=sys.stderr)
    raise StopWithError(msg)
