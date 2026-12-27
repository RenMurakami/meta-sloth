"""sloth-pipeline build: build the .swu of each image, run Gate 1, archive."""

import time

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.check_build_inputs import check_build_inputs
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step2_build.create_build_record import create_build_record
from sloth_pipeline.steps.step2_build.save_build_outputs import save_build_outputs
from sloth_pipeline.steps.step3_gate1.run_gate1 import run_gate1
from sloth_pipeline.tools.archive.add_build import move_into_archive
from sloth_pipeline.tools.archive.set_build_status import FAILED, set_build_status, set_gate1_result
from sloth_pipeline.tools.container.find_build_outputs import find_build_outputs
from sloth_pipeline.tools.container.run_kas_in_container import run_kas_in_container


def _add_build_arguments(parser):
    parser.add_argument("--image", choices=("both", "prod", "dev"), default="both",
                        help="which image(s) to build (default: both)")
    parser.add_argument("--tegraflash", action="store_true",
                        help="also archive the tegraflash bundle (2.5 GB per image), "
                             "for a release or a full reflash")


@define_command("build", "build, run Gate 1 and archive", arguments=_add_build_arguments)
def build_command(args):
    cfg = Settings()
    check_build_inputs(cfg)
    kinds = ["prod", "dev"] if args.image == "both" else [args.image]
    lock = allow_only_one_run(cfg.build_lock)  # held until the process ends
    if not lock:
        stop_with_error(f"another sloth-pipeline build is using {cfg.build_dir}")

    build, stage = create_build_record(cfg)
    build_id = build["id"]
    print(f"sloth-pipeline: build {build_id}  ({', '.join(IMAGES[k] for k in kinds)})")
    if build["dirty_state_files"]:
        print("  uncommitted changes are built; saved as " + ", ".join(build["dirty_state_files"]))

    t0 = time.monotonic()
    targets = [f"{IMAGES[k]}-swupdate" for k in kinds]
    rc = run_kas_in_container(cfg, build_id, targets, stage / "build.log")
    build["kas_exit"] = rc
    build["build_seconds"] = round(time.monotonic() - t0)
    if rc != 0:
        build["status"] = FAILED
        build["failure"] = f"kas exited with {rc}; see build.log"
        move_into_archive(stage, cfg.archive, build)
        print(f"\nsloth-pipeline: {build_id}: build FAILED (kas exit {rc}). "
              f"Log: {cfg.archive / build_id / 'build.log'}")
        return 1

    sums = []
    for kind in kinds:
        print()
        img = build["images"][kind] = {"image": IMAGES[kind]}
        outputs = find_build_outputs(cfg, IMAGES[kind])
        set_gate1_result(img, run_gate1(cfg, build, kind, IMAGES[kind], outputs,
                                        "the deploy directory", stage))
        sums += save_build_outputs(outputs, stage, img, args.tegraflash)
    (stage / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    good = set_build_status(build)
    move_into_archive(stage, cfg.archive, build)
    print(f"\nsloth-pipeline: {build_id}: Gate 1 {'PASS' if good else 'FAIL'}"
          f"  -> {cfg.archive / build_id}")
    return 0 if good else 1
