"""sloth-pipeline list: one line per archived build."""

from sloth_pipeline.commands._define_command import define_command
from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.tools.archive.load_builds import find_incomplete_builds, load_builds


@define_command("list", "list archived builds")
def list_command(args):
    cfg = Settings()
    if not cfg.archive.is_dir():
        stop_with_error(f"archive {cfg.archive} does not exist")
    builds = load_builds(cfg.archive)
    incomplete = find_incomplete_builds(cfg.archive)
    if not builds and not incomplete:
        print(f"no builds in {cfg.archive}")
        return 0
    print(f"{'ID':<30} {'prod':<9} {'dev':<9} {'swu prod':>9} {'swu dev':>9}  meta-sloth")
    for build in builds:
        print(_line(build))
    for build_id in incomplete:
        print(f"{build_id:<30} (incomplete: interrupted or still running)")
    return 0


def _line(build):
    status, size = {}, {}
    for kind in ("prod", "dev"):
        # A failed kas run has no images; "-" means not built.
        img = build.get("images", {}).get(
            kind, {"status": "failed" if build["status"] == "failed" else "-"})
        status[kind] = img["status"]
        size[kind] = bytes_to_readable(img["swu_size"]) if img.get("swu_size") else "-"
    meta_sloth = build.get("repos", {}).get("meta-sloth", {})
    note = meta_sloth.get("short", "?") + (" dirty" if meta_sloth.get("dirty") else "")
    return (f"{build['id']:<30} {status['prod']:<9} {status['dev']:<9} "
            f"{size['prod']:>9} {size['dev']:>9}  {note}")
