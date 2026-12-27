"""Sending a .swu to SWUpdate on the board."""

import contextlib
import subprocess
import tempfile

from sloth_pipeline.common.read_with_progress import read_with_progress
from sloth_pipeline.tools.board import ssh


def send_swu(board, swu):
    """Stream a .swu into swupdate-client.  Return (installed, its output)."""
    # The output goes to a file: a pipe nobody reads could fill up and stop
    # the transfer.
    with tempfile.TemporaryFile() as out:
        p = subprocess.Popen([*ssh.SSH, board, "swupdate-client"], stdin=subprocess.PIPE,
                             stdout=out, stderr=subprocess.STDOUT)
        try:
            for block in read_with_progress(swu, messages=10):
                p.stdin.write(block)
        except BrokenPipeError:
            pass  # SWUpdate refused the file; its exit status says so.
        with contextlib.suppress(BrokenPipeError):
            p.stdin.close()
        status = p.wait()
        out.seek(0)
        return status == 0, out.read().decode(errors="replace")
