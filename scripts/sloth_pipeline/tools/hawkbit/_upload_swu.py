"""Sending a .swu to hawkBit."""

import uuid

from sloth_pipeline.common.read_with_progress import read_with_progress
from sloth_pipeline.tools.hawkbit.call_hawkbit import send_to_hawkbit


def upload_swu(server, module_id, swu, sha256):
    """Store a .swu in a software module.  hawkBit refuses it if the sha256 is another one."""
    boundary = uuid.uuid4().hex
    start = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
             f"filename=\"{swu.name}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode()
    end = f"\r\n--{boundary}--\r\n".encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}",
               "Content-Length": str(len(start) + swu.stat().st_size + len(end))}
    path = f"softwaremodules/{module_id}/artifacts?sha256sum={sha256}"
    send_to_hawkbit(server, "POST", path, _stream(start, swu, end), headers, timeout=600)


def _stream(start, swu, end):
    """The body in pieces: the .swu is too big for the memory."""
    yield start
    yield from read_with_progress(swu, messages=4)
    yield end
