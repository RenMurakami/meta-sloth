"""Trying again when a connection fails."""

import time

TRIES = 3
PAUSE = 30


def try_three_times(action, error):
    """Return action().  After an error of this type wait 30 seconds and try again.

    The third error is raised.
    """
    for number in range(1, TRIES + 1):
        try:
            return action()
        except error as e:
            if number == TRIES:
                raise
            print(f"  try {number} of {TRIES}: {e}; again in {PAUSE} seconds")
            time.sleep(PAUSE)
