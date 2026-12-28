"""Step 8: show the result on GitHub Actions.

GitHub's machines have too little disk for a build, so the PC sends only the
result.  The folders:

  content/   what a report says: its parts, passed or failed, with their logs
  privacy/   hide what is private in the logs
  upload/    write the report as files, pack them, and send them to GitHub
"""

from .content.collect_results import collect_results
from .content.make_report import make_report
from .content.record_part import record_part
from .privacy.find_private_values import find_private_values
from .upload.publish_ci_result import publish_ci_result
from .upload.send_result_to_github import send_result_to_github
from .upload.write_report_files import write_report_files

# The entries, in the order they are used.
__all__ = [
    "publish_ci_result",      # `ci`: collect, make and send, all in one
    "record_part",            # `cd`: do one part of the work and keep its log
    "collect_results",        # `report`: what a build in the archive passed
    "make_report",            # `cd`, `report`: the parts, the title and the state
    "send_result_to_github",  # `cd`, `report`: start the workflow that shows them
    "find_private_values",    # `report --preview`: what to hide
    "write_report_files",     # `report --preview`: the files, without sending them
]
