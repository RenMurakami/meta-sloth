"""Step 8: show the result on GitHub Actions.

GitHub's machines have too little disk for a build, so the PC sends only the
result.  write_report_files hides what is private: each log goes through
_make_log_public (_mask_private_values, then _find_unmasked_values).
"""

from .collect_results import collect_results
from .find_private_values import find_private_values
from .make_report import make_report
from .print_background_run_info import print_background_run_info
from .record_part import record_part
from .report_ci_result import report_ci_result
from .send_result_to_github import send_result_to_github
from .write_report_files import write_report_files

# The entries, in the order they are used.
__all__ = [
    "print_background_run_info",  # `ci`, `cd`: where to see a run in the background
    "report_ci_result",           # `ci`: collect, make and send, all in one
    "record_part",                # `cd`: do one part of the work and keep its log
    "collect_results",            # `report`: what a build in the archive passed
    "make_report",                # `cd`, `report`: the parts, the title and the state
    "send_result_to_github",      # `cd`, `report`: write the files and push them
    "find_private_values",        # `report --preview`: what to hide
    "write_report_files",         # `report --preview`: the files, without sending them
]
