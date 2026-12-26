"""What has to be there before a build starts."""

import shutil

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.common.stop_with_error import stop_with_error

# Free space the archive needs before a build starts.
MIN_FREE = 10 * 1024**3


def check_build_inputs(cfg):
    """Stop if something a build needs is missing."""
    if not shutil.which("docker"):
        stop_with_error("docker not found")
    if not (cfg.ws / "docker" / "yocto-shell.sh").exists():
        stop_with_error(f"{cfg.ws}/docker/yocto-shell.sh not found (is SLOTH_WORKSPACE right?)")
    for part in cfg.kas_config.split(":"):
        if not (cfg.ws / part).is_file():
            stop_with_error(f"kas file {part} not found in {cfg.ws}")
    for p, name in ((cfg.keys, "SLOTH_SSH_AUTHORIZED_KEYS"),
                    (cfg.pwhash, "SLOTH_ROOT_PASSWORD_HASH_FILE"),
                    (cfg.sign_key, "SLOTH_SWUPDATE_KEY"),
                    (cfg.sign_pubkey, "SLOTH_SWUPDATE_PUBKEY")):
        if not p.is_file():
            stop_with_error(f"{name}: {p} not found.  The pipeline builds both images with a "
                            f"root key and a root password, and signs the .swu; see "
                            f"meta-sloth/README.md, 'Secrets for a build'.")
    if not cfg.archive.is_dir():
        stop_with_error(f"archive {cfg.archive} does not exist; create it first "
                        f"(mkdir -p {cfg.archive})")
    free = shutil.disk_usage(cfg.archive).free
    if free < MIN_FREE:
        stop_with_error(f"only {bytes_to_readable(free)} free in {cfg.archive}; "
                        "a build needs about 4 GB (more with --tegraflash)")
