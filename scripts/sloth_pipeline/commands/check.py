"""sloth-pipeline check <ID>: run Gate 1 again on an archived build.

Useful after Gate 1 itself changed.  It rewrites gate1-<kind>.txt and the
Gate 1 part of build.json; the build is not touched.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.add_build_id_argument import add_build_id_argument
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step3_gate1.run_gate1 import run_gate1
from sloth_pipeline.tools.archive.build_json import load_build_json, save_build_json
from sloth_pipeline.tools.archive.set_build_status import set_build_status, set_gate1_result


def _add_check_arguments(parser):
    add_build_id_argument(parser)


@define_command("check", "run Gate 1 again on an archived build", arguments=_add_check_arguments)
def check_command(args):
    cfg = Settings()
    directory = cfg.archive / args.id
    build = load_build_json(cfg.archive, args.id)
    if not build.get("images"):
        stop_with_error(f"{args.id} has no images to check (status {build.get('status')})")
    for kind, img in build["images"].items():
        files = {k: directory / name for k, name in img.get("files", {}).items()}
        gate1 = run_gate1(cfg, build, kind, img["image"], files, "the archive", directory)
        set_gate1_result(img, gate1)
    good = set_build_status(build)
    save_build_json(directory, build)
    return 0 if good else 1
