"""sloth-pipeline list: one line per archived build."""

from .. import archive
from ..common import die, human
from ..config import Config


def run(args):
    cfg = Config()
    if not cfg.archive.is_dir():
        die(f"archive {cfg.archive} does not exist")
    builds = archive.load_builds(cfg.archive)
    incomplete = archive.incomplete_builds(cfg.archive)
    if not builds and not incomplete:
        print(f"no builds in {cfg.archive}")
        return 0

    print(f"{'ID':<30} {'prod':<9} {'dev':<9} {'swu prod':>9} {'swu dev':>9}  meta-sloth")
    for b in builds:
        cols = []
        for kind in ("prod", "dev"):
            img = b.get("images", {}).get(kind)
            if img:
                size = img.get("swu_size")
                cols.append((img["status"], human(size) if size else "-"))
            else:
                # A failed kas run has no images; "-" means not built.
                cols.append(("failed" if b["status"] == "failed" else "-", "-"))
        ms = b.get("repos", {}).get("meta-sloth", {})
        note = ms.get("short", "?") + (" dirty" if ms.get("dirty") else "")
        print(f"{b['id']:<30} {cols[0][0]:<9} {cols[1][0]:<9} "
              f"{cols[0][1]:>9} {cols[1][1]:>9}  {note}")
    for build_id in incomplete:
        print(f"{build_id:<30} (incomplete: interrupted or still running)")
    return 0
