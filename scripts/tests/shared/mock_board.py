"""A board that gives the answers a test tells it, and records what it was told to do."""

import contextlib
import importlib
from unittest import mock

from shared import test_support  # noqa: F401 - makes sloth_pipeline importable
from sloth_pipeline.tools.board import ssh
from sloth_pipeline.tools.board.state import _STATE_COMMAND

# The file, not the function of the same name that the step's __init__.py gives.
WRITE_OTHER_SLOT = importlib.import_module("sloth_pipeline.steps.step4_install.write_other_slot")

FAKE_GATE2_PASS = "PASS  swupdate runs: active\n=== summary: 0 FAIL\n"
FAKE_GATE2_FAIL = "FAIL  no failed units\n=== summary: 1 FAIL\n"
FAKE_LOG = "the log of the bad build\n"


def fake_state(build, boot, health="ok", image="sloth-image", machine="m"):
    """What the board says about itself.  An even boot is in slot 0, an odd one in slot 1."""
    return (f"BOOT_ID = {boot}\nSLOT = {boot % 2}\nHEALTH = {health}\n"
            f"SLOTH_BUILD_ID = {build}\nIMAGE_BASENAME = {image}\nMACHINE = {machine}\n")


@contextlib.contextmanager
def mock_board(states, checks=(FAKE_GATE2_PASS,), installed=True, can_switch=True, log=FAKE_LOG,
               written=(True,)):
    """with mock_board(...) as calls: calls lists what the board was told to do.

    states, checks and written (is an update ready to start?) are its answers, in
    order; the last one repeats, and None stands for no connection.
    """
    calls, states, checks, written = [], list(states), list(checks), list(written)

    def mock_try_run(address, command, stdin=b"", timeout=60):
        if command == _STATE_COMMAND:
            now = states.pop(0) if len(states) > 1 else states[0]
            if now is None:
                raise ssh.BoardUnreachable("down")
            return 0, now
        if "installed-slot" in command:
            ready = written.pop(0) if len(written) > 1 else written[0]
            if ready is None:
                raise ssh.BoardUnreachable("down")
            return (0 if ready else 1), ""
        if "set-active-boot-slot" in command:
            calls.append("switch " + command.split("set-active-boot-slot ")[1][0])
            return (0 if can_switch else 1), ""
        if "journalctl" in command:
            calls.append("log")
            if log is None:
                raise ssh.BoardUnreachable("down")
            return 0, log
        if "reboot" in command:
            calls.append("reboot")
            return 0, ""
        calls.append("check")
        result = checks.pop(0) if len(checks) > 1 else checks[0]
        if result is None:
            raise ssh.BoardUnreachable("Timeout, server not responding.")
        return 0, result

    def mock_install(address, swu):
        calls.append("install")
        return installed, "SWUpdate *failed* !\n"

    with mock.patch.object(ssh, "try_to_run_on_board", mock_try_run), \
            mock.patch.object(WRITE_OTHER_SLOT, "send_swu", mock_install):
        yield calls
