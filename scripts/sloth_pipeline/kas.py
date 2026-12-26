"""Running kas in the yocto-jetson-buildenv container, and where its outputs land."""

import os
import subprocess
import sys


def build_outputs(cfg, image):
    """The files one image's build leaves in the deploy directory, by key."""
    base = f"{image}-{cfg.machine}"
    return {
        "swu": cfg.deploy / f"{base}.swu",
        "manifest": cfg.deploy / f"{base}.rootfs.manifest",
        "spdx": cfg.deploy / f"{base}.rootfs.spdx.json",
        "testdata": cfg.deploy / f"{base}.rootfs.testdata.json",
        "tegraflash": cfg.deploy / f"{base}.rootfs.tegraflash-tar.zst",
    }


def docker_image_id(cfg):
    """The image ID of the build container, recorded so a build can be redone."""
    return subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", cfg.docker_image],
        capture_output=True, text=True).stdout.strip()


def run_kas(cfg, build_id, targets, log_path):
    """kas build the targets in the container; tee the output to log_path.

    Returns kas's exit status (130 when interrupted with Ctrl-C).
    """
    cmd = [str(cfg.ws / "docker" / "yocto-shell.sh"), "env",
           f"SLOTH_BUILD_ID={build_id}",
           f"KAS_BUILD_DIR={cfg.in_container(cfg.build_dir)}",
           f"SLOTH_SSH_AUTHORIZED_KEYS={cfg.in_container(cfg.keys)}",
           f"SLOTH_ROOT_PASSWORD_HASH_FILE={cfg.in_container(cfg.pwhash)}",
           f"SLOTH_SWUPDATE_KEY={cfg.in_container(cfg.sign_key)}",
           f"SLOTH_SWUPDATE_PUBKEY={cfg.in_container(cfg.sign_pubkey)}"]
    if cfg.kas_work_dir:
        cfg.kas_work_dir.mkdir(parents=True, exist_ok=True)
        cmd.append(f"KAS_WORK_DIR={cfg.in_container(cfg.kas_work_dir)}")
    cmd += ["kas", "build", cfg.kas_config]
    for t in targets:
        cmd += ["--target", t]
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
