"""Running commands on the board over SSH, installing a .swu and rebooting."""

import contextlib
import subprocess
import tempfile
import time

from .common import die, human
from .gate1 import parse_buildinfo

# BatchMode: fail instead of asking for a password.  ServerAlive*: give up
# after a minute when the board disappears in the middle of a command.
SSH = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
       "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4")

# Prints "NAME = value" lines, like /etc/buildinfo.  sloth-boot-ok makes
# /run/sloth-health-ok once the boot has passed the health gate.
STATE_COMMAND = """\
echo "BOOT_ID = $(cat /proc/sys/kernel/random/boot_id)"
echo "SLOT = $(nvbootctrl -t rootfs get-current-slot)"
if [ -e /run/sloth-health-ok ]; then echo "HEALTH = ok"; else echo "HEALTH = no"; fi
cat /etc/buildinfo"""

# From a reboot to a boot that passed the health gate.  A healthy build needs
# about two minutes.  A build that fails the gate is started three times before
# UEFI goes back to the other slot, and that has to fit in too.
BOOT_TIMEOUT = 15 * 60


class Unreachable(Exception):
    """SSH could not reach the board, or lost it."""


def try_run(board, command, stdin=b"", timeout=60):
    """Run command on the board and return (exit status, output).

    stdin is what the command reads; it is empty by default, so a command
    never waits for the terminal.  ssh uses status 255 for its own errors, so
    255 means the board was not reached.
    """
    try:
        p = subprocess.run([*SSH, board, command], input=stdin, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        raise Unreachable(f"no answer within {timeout} s") from None
    text = p.stdout.decode(errors="replace")
    if p.returncode == 255:
        # The last line is ssh's own message; the rest is the command's output.
        raise Unreachable((text.strip().splitlines() or ["ssh failed"])[-1])
    return p.returncode, text


def run(board, command, stdin=b"", timeout=60):
    """try_run() for a board that has to be there: stop if it is not."""
    try:
        return try_run(board, command, stdin, timeout)
    except Unreachable as e:
        die(f"cannot reach the board (is SLOTH_BOARD right?): {e}")


def state(board, must_reach=True):
    """What the board runs now: BOOT_ID, SLOT, HEALTH and /etc/buildinfo."""
    _, text = run(board, STATE_COMMAND) if must_reach else try_run(board, STATE_COMMAND)
    return parse_buildinfo(text.encode())


def wait_for_answer(board, timeout, poll=5):
    """Wait until the board can be reached again; return its state.  None: timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with contextlib.suppress(Unreachable):
            return state(board, must_reach=False)
        time.sleep(poll)
    return None


def install(board, swu):
    """Stream a .swu into swupdate-client.  Return (installed, its output)."""
    size, sent, shown = swu.stat().st_size, 0, 0
    # The output goes to a file: a pipe nobody reads could fill up and stop
    # the transfer.
    with open(swu, "rb") as f, tempfile.TemporaryFile() as out:
        p = subprocess.Popen([*SSH, board, "swupdate-client"], stdin=subprocess.PIPE,
                             stdout=out, stderr=subprocess.STDOUT)
        try:
            while block := f.read(4 << 20):
                p.stdin.write(block)
                sent += len(block)
                if sent * 10 // size > shown:
                    shown = sent * 10 // size
                    print(f"  sent {human(sent)} of {human(size)}")
        except BrokenPipeError:
            pass  # SWUpdate refused the file; its exit status says so.
        with contextlib.suppress(BrokenPipeError):
            p.stdin.close()
        status = p.wait()
        out.seek(0)
        return status == 0, out.read().decode(errors="replace")


def boot_problem(after, build_id, image):
    """Why this build does not run after a reboot, or None if it does.

    after is what wait_for_good_boot() returned.
    """
    if after is None:
        return (f"no healthy boot within {BOOT_TIMEOUT // 60} minutes "
                "(or the network to the board is down)")
    if after.get("SLOTH_BUILD_ID") != build_id or after.get("IMAGE_BASENAME") != image:
        return (f"the board runs {after.get('SLOTH_BUILD_ID')} ({after.get('IMAGE_BASENAME')}) "
                "after the reboot")
    return None


def log(board):
    """The log of this boot and the state of the slots, as text."""
    return try_run(board, "nvbootctrl dump-slots-info; nvbootctrl -t rootfs dump-slots-info; "
                          "systemctl --failed --no-pager; journalctl -b --no-pager",
                   timeout=120)[1]


def switch_slot(board, slot):
    """Make slot ("0" or "1") the one the next boot starts.  False if it cannot be.

    The firmware and the rootfs slot always change together: L4TLauncher
    takes the rootfs slot from the firmware's boot chain.
    """
    status, _ = try_run(board, "nvbootctrl -t rootfs dump-slots-info | "
                               f"grep -q '^slot: {slot},.*status: normal' && "
                               f"nvbootctrl set-active-boot-slot {slot}")
    return status == 0


def reboot(board):
    try:
        try_run(board, "systemctl --no-block reboot")
    except Unreachable:
        pass  # The connection may end before ssh gets the exit status.


def wait_for_good_boot(board, old_boot_id, poll=10):
    """Wait for a new boot that has passed the health gate; return its state.

    A build that fails the gate reboots by itself until UEFI goes back to the
    other slot, so the state can be that of the old build.  None: timeout.
    """
    deadline = time.monotonic() + BOOT_TIMEOUT
    last = None
    while time.monotonic() < deadline:
        try:
            now = state(board, must_reach=False)
            if now.get("BOOT_ID") in (None, old_boot_id):
                message = "waiting for the reboot"
            elif now.get("HEALTH") == "ok":
                return now
            else:
                message = f"slot {now.get('SLOT')} is up, health gate not passed yet"
        except Unreachable:
            message = "the board is down"
        if message != last:
            print(f"  {message}")
            last = message
        time.sleep(poll)
    return None
