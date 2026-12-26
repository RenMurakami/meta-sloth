"""Turning a number of bytes into text that is easy to read: 1030000000 -> "1.03 GB"."""


def bytes_to_readable(count):
    """Decimal units, as on the label of a disk: 1 KB is 1000 bytes."""
    if count < 1000:
        return f"{count:.0f} B"
    for unit in ("KB", "MB", "GB", "TB"):
        count /= 1000
        if count < 1000:
            break
    return f"{count:.2f} {unit}"
