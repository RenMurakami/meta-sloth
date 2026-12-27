"""Building a checked-out commit, for `ci`."""

import os
import sys

from sloth_pipeline.config.default_settings import CI_KAS_CONFIG
from sloth_pipeline.tools.process.run_with_recorded_output import run_with_recorded_output


def build_checked_out_commit(ci_dir):
    """Run the `sloth-pipeline build` of the commit in ci_dir.  Returns (exit status, output)."""
    # Settings for the workspace must not reach the build in ci_dir.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("SLOTH_") or k == "SLOTH_ARCHIVE"}
    env.update(SLOTH_WORKSPACE=str(ci_dir), SLOTH_KAS_CONFIG=CI_KAS_CONFIG,
               SLOTH_KAS_WORK_DIR="kas-fetch")
    program = ci_dir / "meta-sloth" / "scripts" / "sloth-pipeline"
    output = []
    status = run_with_recorded_output([sys.executable, str(program), "build"], output.append, env)
    return status, "".join(output)
