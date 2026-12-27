"""Running kas in the yocto-jetson-buildenv container."""

import os

from sloth_pipeline.tools.container._make_kas_command import make_kas_command
from sloth_pipeline.tools.process.run_with_recorded_output import run_with_recorded_output


def run_kas_in_container(cfg, build_id, targets, log_path):
    """kas build the targets in the container; tee the output to log_path.

    Returns kas's exit status (130 when interrupted with Ctrl-C).
    """
    cmd = make_kas_command(cfg, build_id, targets)
    if cfg.kas_work_dir:
        cfg.kas_work_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, YOCTO_WORK=str(cfg.ws), YOCTO_IMAGE=cfg.docker_image)
    # Line-buffered, so the log is current while the build runs (and after a crash).
    with open(log_path, "w", buffering=1) as log:
        log.write("$ " + " ".join(cmd) + "\n")
        status = run_with_recorded_output(
            cmd, log.write, env, cwd=cfg.ws,
            stop_note="\nsloth-pipeline: interrupted, waiting for the build to stop ...")
        if status == 130:
            log.write("\n[interrupted]\n")
        return status
