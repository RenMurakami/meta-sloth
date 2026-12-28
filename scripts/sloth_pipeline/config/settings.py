"""The settings as one object."""

import os
from pathlib import Path

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config import default_settings
from sloth_pipeline.config.program_paths import LAYER_DIR


class Settings:
    """Where everything is.  Paths are host paths; in_container() converts."""

    def __init__(self):
        self.ws = Path(os.environ.get("SLOTH_WORKSPACE", LAYER_DIR.parent)).resolve()

        archive = os.environ.get("SLOTH_ARCHIVE")
        if not archive:
            stop_with_error("SLOTH_ARCHIVE is not set.  Example for WSL (add it to ~/.bashrc):\n"
                            "  export SLOTH_ARCHIVE=/mnt/r/sloth/builds")
        self.archive = Path(archive)

        self.machine = os.environ.get("SLOTH_MACHINE", default_settings.MACHINE)
        self.kas_config = os.environ.get("SLOTH_KAS_CONFIG", default_settings.KAS_CONFIG)
        self.build_dir = self._path("SLOTH_KAS_BUILD_DIR", default_settings.BUILD_DIR)
        # Only for a kas configuration that clones the layers: where to put them.
        kas_work_dir = os.environ.get("SLOTH_KAS_WORK_DIR")
        self.kas_work_dir = (self._inside_ws(kas_work_dir, "SLOTH_KAS_WORK_DIR")
                             if kas_work_dir else None)
        self.deploy = self.build_dir / "tmp" / "deploy" / "images" / self.machine
        self.keys = self._path("SLOTH_SSH_AUTHORIZED_KEYS", default_settings.KEYS)
        self.pwhash = self._path("SLOTH_ROOT_PASSWORD_HASH_FILE", default_settings.PWHASH)
        self.sign_key = self._path("SLOTH_SWUPDATE_KEY", default_settings.SIGN_KEY)
        self.sign_pubkey = self._path("SLOTH_SWUPDATE_PUBKEY", default_settings.SIGN_PUBKEY)
        self.docker_image = os.environ.get("YOCTO_IMAGE", default_settings.DOCKER_IMAGE)
        self.board = os.environ.get("SLOTH_BOARD")
        self.hawkbit_url = os.environ.get("SLOTH_HAWKBIT_URL", default_settings.HAWKBIT_URL)
        self.hawkbit_login = Path(os.environ.get(
            "SLOTH_HAWKBIT_LOGIN", default_settings.HAWKBIT_LOGIN)).expanduser()
        self.hawkbit_target = os.environ.get(
            "SLOTH_HAWKBIT_TARGET", default_settings.HAWKBIT_TARGET)
        self.github_api = os.environ.get("SLOTH_GITHUB_API", default_settings.GITHUB_API)

    def _path(self, name, default):
        """The path setting called name."""
        return self._inside_ws(os.environ.get(name, default), name)

    def _inside_ws(self, value, name):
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
            stop_with_error(f"{name} = {value} is outside the workspace {self.ws}; "
                            f"the build container only sees the workspace (as /work)")
        return p

    def in_container(self, p):
        """The same path as the build container sees it."""
        return "/work/" + str(p.relative_to(self.ws))

    def need_board(self):
        """The board's SSH address, for the commands that talk to it."""
        if not self.board:
            stop_with_error("SLOTH_BOARD is not set.  Example (add it to ~/.bashrc):\n"
                            "  export SLOTH_BOARD=root@<board-ip>")
        return self.board

    def need_ci_dir(self):
        """Where `ci` checks out and builds.  Its lock and log file lie next to it."""
        ci_dir = Path(os.environ.get("SLOTH_CI_DIR", Path.home() / "sloth-ci")).resolve()
        if ci_dir == self.ws or self.ws in ci_dir.parents:
            stop_with_error(f"SLOTH_CI_DIR = {ci_dir} is inside the workspace {self.ws}")
        ci_dir.parent.mkdir(parents=True, exist_ok=True)
        return ci_dir

    def need_secret_files(self):
        """The files a build needs that are not on GitHub: [(path, its usual name)]."""
        files = (("SLOTH_SSH_AUTHORIZED_KEYS", self.keys, default_settings.KEYS),
                 ("SLOTH_ROOT_PASSWORD_HASH_FILE", self.pwhash, default_settings.PWHASH),
                 ("SLOTH_SWUPDATE_KEY", self.sign_key, default_settings.SIGN_KEY),
                 ("SLOTH_SWUPDATE_PUBKEY", self.sign_pubkey, default_settings.SIGN_PUBKEY))
        for setting, path, _ in files:
            if not path.is_file():
                stop_with_error(f"{setting}: {path} not found.  The pipeline builds both images "
                                "with a root key and a root password, and signs the .swu; see "
                                "meta-sloth/README.md, 'Secrets for a build'.")
        return [(path, usual_name) for _, path, usual_name in files]

    @property
    def ci_lock(self):
        """Whoever works in the directory of CI holds this file; see allow_only_one_run()."""
        ci_dir = self.need_ci_dir()
        return ci_dir.with_name(ci_dir.name + ".lock")

    @property
    def cd_lock(self):
        """The `cd` that works with the board holds this file; see allow_only_one_run()."""
        ci_dir = self.need_ci_dir()
        return ci_dir.with_name(ci_dir.name + "-cd.lock")

    @property
    def build_lock(self):
        """Whoever builds in the build directory holds this file; see allow_only_one_run()."""
        self.build_dir.mkdir(parents=True, exist_ok=True)
        return self.build_dir / ".sloth-pipeline.lock"
