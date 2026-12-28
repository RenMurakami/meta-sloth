"""Doing one part of the work and keeping what a report needs of it."""

from sloth_pipeline.common.keep_output import keep_output
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.tools.board.ssh import BoardUnreachable
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitRefused, HawkbitUnreachable

_ERRORS = (HawkbitRefused, HawkbitUnreachable, BoardUnreachable)


def record_part(parts, part, action, *args):
    """Return action(*args), or None after an error.  Add what it printed to parts[part].

    parts is {part: (passed, log)}, as make_report() takes it.
    """
    _, before = parts.get(part, (True, ""))
    result = None
    with keep_output() as log:
        try:
            result = action(*args)
        except StopWithError:
            pass  # it has printed why
        except _ERRORS as e:
            print(f"sloth-pipeline: {e}")
    parts[part] = (result is not None, before + log.getvalue())
    return result
