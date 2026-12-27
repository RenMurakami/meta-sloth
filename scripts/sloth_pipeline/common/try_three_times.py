"""Trying again when a connection fails."""

import time

_TRIES = 3
_PAUSE = 30


def try_three_times(action, error):
    """Return action().  After an error of this type wait 30 seconds and try again.

    The third error is raised.
    """
    for number in range(1, _TRIES + 1):
        try:
            return action()
        except error as e:
            if number == _TRIES:
                raise
            print(f"  try {number} of {_TRIES}: {e}; again in {_PAUSE} seconds")
            time.sleep(_PAUSE)
