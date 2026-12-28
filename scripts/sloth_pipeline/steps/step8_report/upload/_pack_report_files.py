"""A report as one text, because a workflow on GitHub takes only text."""

import base64
import io
import tarfile

# GitHub takes 65,535 characters; the rest is for the title.
_LIMIT = 65_000
_SHORTENED = "(The start is left out here.  The whole log is in the archive on the PC.)\n"


def pack_report_files(directory):
    """The files of a report as a .tar.gz in base64.

    If that is too much for GitHub, the logs in the directory get shorter first.  That
    happens to the log of a build that starts from nothing.
    """
    while len(packed := _pack(directory)) > _LIMIT and _shorten_longest_log(directory):
        pass
    return packed


def _shorten_longest_log(directory):
    """Leave out its first half: an error is at the end.  False if there is little left."""
    longest = max(directory.glob("*.txt"), key=lambda path: path.stat().st_size)
    text = longest.read_text()
    longest.write_text(_SHORTENED + text[len(text) // 2:].partition("\n")[2])
    return len(text) > 1000


def _pack(directory):
    result = io.BytesIO()
    with tarfile.open(fileobj=result, mode="w:gz") as tar:
        for path in sorted(directory.iterdir()):
            # tar.add() would write the user name of this PC into it.
            entry = tarfile.TarInfo(path.name)
            entry.size, entry.mtime = path.stat().st_size, int(path.stat().st_mtime)
            with path.open("rb") as file:
                tar.addfile(entry, file)
    return base64.b64encode(result.getvalue()).decode()
