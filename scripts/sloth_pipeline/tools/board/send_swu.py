"""Sending a .swu to SWUpdate on the board."""

import contextlib
import subprocess
import tempfile

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.tools.board import ssh


def send_swu(board, swu):
    """Stream a .swu into swupdate-client.  Return (installed, its output)."""
    size, sent, shown = swu.stat().st_size, 0, 0
    # The output goes to a file: a pipe nobody reads could fill up and stop
    # the transfer.
    with open(swu, "rb") as f, tempfile.TemporaryFile() as out:
        p = subprocess.Popen([*ssh.SSH, board, "swupdate-client"], stdin=subprocess.PIPE,
                             stdout=out, stderr=subprocess.STDOUT)
        try:
            while block := f.read(4 << 20):
                p.stdin.write(block)
                sent += len(block)
                if sent * 10 // size > shown:
                    shown = sent * 10 // size
                    print(f"  sent {bytes_to_readable(sent)} of {bytes_to_readable(size)}")
        except BrokenPipeError:
            pass  # SWUpdate refused the file; its exit status says so.
        with contextlib.suppress(BrokenPipeError):
            p.stdin.close()
        status = p.wait()
        out.seek(0)
        return status == 0, out.read().decode(errors="replace")
