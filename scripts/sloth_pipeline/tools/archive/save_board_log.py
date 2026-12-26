"""Keeping the log of the board with its build."""

from sloth_pipeline.config.image_names import find_image_kind
from sloth_pipeline.tools.archive.build_json import find_build_json


def save_board_log(archive, build_id, image, text):
    """Write board-log-<kind>.txt of a build; None if it is not archived."""
    kind = find_image_kind(image)
    if kind is None or find_build_json(archive, build_id) is None:
        return None
    path = archive / build_id / f"board-log-{kind}.txt"
    path.write_text(text)
    return path
