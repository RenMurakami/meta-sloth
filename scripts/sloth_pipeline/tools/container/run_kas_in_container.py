"""Running kas in the yocto-jetson-buildenv container."""

import os
import subprocess
import sys

from sloth_pipeline.tools.container.make_kas_command import make_kas_command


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
        proc = subprocess.Popen(cmd, cwd=cfg.ws, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
        try:
            for line in proc.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                log.write(line)
            return proc.wait()
        except KeyboardInterrupt:
            print("\nsloth-pipeline: interrupted, waiting for the build to stop ...",
                  file=sys.stderr)
            proc.wait()
            log.write("\n[interrupted]\n")
            return 130
