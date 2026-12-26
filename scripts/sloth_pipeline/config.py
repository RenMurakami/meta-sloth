"""Settings from the environment, and the checks a build needs before it starts.

Every setting is an environment variable; scripts/README.md lists them.
"""

import os
import shutil
from pathlib import Path

from .common import die, human

# The images the pipeline builds, by the short name used on the command line,
# in build.json and in the gate1-<kind>.txt file names.
IMAGES = {"prod": "sloth-image", "dev": "sloth-image-dev"}

# Free space the archive needs before a build starts.
MIN_FREE = 10 * 1024**3

# meta-sloth itself: this file is meta-sloth/scripts/sloth_pipeline/config.py.
LAYER_DIR = Path(__file__).resolve().parents[2]

DEFAULT_KAS_CONFIG = "meta-sloth/kas/sloth-orin-nano.yml:meta-sloth/kas/machine-nvme.yml"
DEFAULT_MACHINE = "sloth-orin-nano-nvme"
DEFAULT_BUILD_DIR = "build-sloth"
DEFAULT_KEYS = "sloth-authorized_keys"
DEFAULT_PWHASH = "sloth-root-password.hash"
DEFAULT_SIGN_KEY = "sloth-swupdate.key"
DEFAULT_SIGN_PUBKEY = "sloth-swupdate.pub"
DEFAULT_DOCKER_IMAGE = "yocto-jetson:wrynose"


class Config:
    """Where everything is.  Paths are host paths; in_container() converts."""

    def __init__(self, need_build=False):
        self.ws = Path(os.environ.get("SLOTH_WORKSPACE", LAYER_DIR.parent)).resolve()

        archive = os.environ.get("SLOTH_ARCHIVE")
        if not archive:
            die("SLOTH_ARCHIVE is not set.  Example for WSL (add it to ~/.bashrc):\n"
                "  export SLOTH_ARCHIVE=/mnt/r/sloth/builds")
        self.archive = Path(archive)

        self.machine = os.environ.get("SLOTH_MACHINE", DEFAULT_MACHINE)
        self.kas_config = os.environ.get("SLOTH_KAS_CONFIG", DEFAULT_KAS_CONFIG)
        self.build_dir = self.inside_ws(os.environ.get("SLOTH_KAS_BUILD_DIR", DEFAULT_BUILD_DIR),
                                        "SLOTH_KAS_BUILD_DIR")
        # Only for a kas configuration that clones the layers: where to put them.
        kas_work_dir = os.environ.get("SLOTH_KAS_WORK_DIR")
        self.kas_work_dir = (self.inside_ws(kas_work_dir, "SLOTH_KAS_WORK_DIR")
                             if kas_work_dir else None)
        self.deploy = self.build_dir / "tmp" / "deploy" / "images" / self.machine
        self.keys = self.inside_ws(os.environ.get("SLOTH_SSH_AUTHORIZED_KEYS", DEFAULT_KEYS),
                                   "SLOTH_SSH_AUTHORIZED_KEYS")
        self.pwhash = self.inside_ws(os.environ.get("SLOTH_ROOT_PASSWORD_HASH_FILE",
                                                    DEFAULT_PWHASH),
                                     "SLOTH_ROOT_PASSWORD_HASH_FILE")
        self.sign_key = self.inside_ws(os.environ.get("SLOTH_SWUPDATE_KEY", DEFAULT_SIGN_KEY),
                                       "SLOTH_SWUPDATE_KEY")
        self.sign_pubkey = self.inside_ws(os.environ.get("SLOTH_SWUPDATE_PUBKEY",
                                                         DEFAULT_SIGN_PUBKEY),
                                          "SLOTH_SWUPDATE_PUBKEY")
        self.docker_image = os.environ.get("YOCTO_IMAGE", DEFAULT_DOCKER_IMAGE)
        self.board = os.environ.get("SLOTH_BOARD")

        if need_build:
            self.check_build_inputs()

    def inside_ws(self, value, name):
        """Resolve a path setting; it must lie inside the workspace."""
        # Accept the container spelling too (/work/... is the workspace there),
        # since the same variables are exported for kas inside the container.
        if value == "/work" or value.startswith("/work/"):
            value = str(self.ws / value[len("/work/"):])
        p = Path(value)
        p = (p if p.is_absolute() else self.ws / p).resolve()
        try:
            p.relative_to(self.ws)
        except ValueError:
            die(f"{name} = {value} is outside the workspace {self.ws}; "
                f"the build container only sees the workspace (as /work)")
        return p

    def in_container(self, p):
        """The same path as the build container sees it."""
        return "/work/" + str(p.relative_to(self.ws))

    def need_board(self):
        """The board's SSH address, for the commands that talk to it."""
        if not self.board:
            die("SLOTH_BOARD is not set.  Example (add it to ~/.bashrc):\n"
                "  export SLOTH_BOARD=root@<board-ip>")
        return self.board

    def check_build_inputs(self):
        if not shutil.which("docker"):
            die("docker not found")
        if not (self.ws / "docker" / "yocto-shell.sh").exists():
            die(f"{self.ws}/docker/yocto-shell.sh not found (is SLOTH_WORKSPACE right?)")
        for part in self.kas_config.split(":"):
            if not (self.ws / part).is_file():
                die(f"kas file {part} not found in {self.ws}")
        for p, name in ((self.keys, "SLOTH_SSH_AUTHORIZED_KEYS"),
                        (self.pwhash, "SLOTH_ROOT_PASSWORD_HASH_FILE"),
                        (self.sign_key, "SLOTH_SWUPDATE_KEY"),
                        (self.sign_pubkey, "SLOTH_SWUPDATE_PUBKEY")):
            if not p.is_file():
                die(f"{name}: {p} not found.  The pipeline builds both images with a "
                    f"root key and a root password, and signs the .swu; see "
                    f"meta-sloth/README.md, 'Secrets for a build'.")
        if not self.archive.is_dir():
            die(f"archive {self.archive} does not exist; create it first "
                f"(mkdir -p {self.archive})")
        free = shutil.disk_usage(self.archive).free
        if free < MIN_FREE:
            die(f"only {human(free)} free in {self.archive}; a build needs about 4 GB "
                f"(more with --tegraflash)")
