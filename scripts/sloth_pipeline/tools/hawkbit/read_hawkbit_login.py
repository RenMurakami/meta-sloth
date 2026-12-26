"""Where hawkBit is, and how to log in."""

from dataclasses import dataclass, field

from sloth_pipeline.common.stop_with_error import stop_with_error


@dataclass
class HawkbitServer:
    """A hawkBit server.  Its password is never printed."""
    url: str
    user: str
    password: str = field(repr=False)


def read_hawkbit_login(url, path):
    """Read HAWKBIT_USER and HAWKBIT_PASSWORD from a file of NAME=value lines."""
    if not path.is_file():
        stop_with_error(f"{path} not found; it holds the login of hawkBit (SLOTH_HAWKBIT_LOGIN)")
    values = dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    login = [values.get(name, "").strip().strip("'\"")
             for name in ("HAWKBIT_USER", "HAWKBIT_PASSWORD")]
    if not all(login):
        stop_with_error(f"HAWKBIT_USER or HAWKBIT_PASSWORD is missing in {path}")
    return HawkbitServer(url, *login)
