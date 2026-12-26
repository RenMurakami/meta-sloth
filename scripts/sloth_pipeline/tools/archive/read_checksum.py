"""The checksums that were stored with a build."""

from sloth_pipeline.common.stop_with_error import stop_with_error


def read_checksum(directory, name):
    """The sha256 of a file, from SHA256SUMS of its build."""
    for line in (directory / "SHA256SUMS").read_text().splitlines():
        checksum, _, file = line.partition("  ")
        if file == name:
            return checksum
    stop_with_error(f"{directory}/SHA256SUMS has no {name}")
