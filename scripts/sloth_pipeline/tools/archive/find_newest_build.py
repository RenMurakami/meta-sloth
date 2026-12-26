"""Finding the build of a commit."""

from sloth_pipeline.tools.archive.load_builds import load_builds


def find_newest_build(archive, commit, since="", kas_config=None):
    """build.json of the newest build of a workspace commit, or None.

    since: only builds started then or later; kas_config: only builds made with it.
    """
    for b in reversed(load_builds(archive)):
        if (b["repos"].get("workspace", {}).get("commit") == commit and b["started"] >= since
                and kas_config in (None, b.get("kas_config"))):
            return b
    return None
