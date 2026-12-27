"""Starting another sloth-pipeline that goes on after this one, for the Git hook."""

import sys

from sloth_pipeline.config.program_paths import PROGRAM
from sloth_pipeline.tools.process._start_in_background import start_in_background


def start_pipeline_in_background(ws, arguments, log):
    """Run `sloth-pipeline ARGUMENTS` with its output in the file log.  Return the process ID."""
    return start_in_background([sys.executable, str(PROGRAM), *arguments, "--log", str(log)],
                               ws, log)
