"""The size of the .swu before this one."""

from sloth_pipeline.tools.archive.load_builds import load_builds


def find_previous_swu_size(archive, kind, before_id):
    """(swu size, build ID) of the newest earlier build that has this image."""
    for b in reversed(load_builds(archive)):
        if b["id"] >= before_id:
            continue
        img = b.get("images", {}).get(kind)
        if img and img.get("swu_size"):
            return (img["swu_size"], b["id"])
    return None
