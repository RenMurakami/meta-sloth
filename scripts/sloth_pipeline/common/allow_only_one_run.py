"""Two builds at once would damage each other: the second one has to wait or stop."""

import fcntl


def allow_only_one_run(path, wait_message=None):
    """Reserve path for this run; keep what is returned until the work is done.

    The reservation (a file lock) ends with the process at the latest, also after
    a crash.  If another run has it: print wait_message and wait, or return None
    if there is no message.
    """
    lock = open(path, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        if not wait_message:
            return None
        print(wait_message)
        fcntl.flock(lock, fcntl.LOCK_EX)
    return lock
