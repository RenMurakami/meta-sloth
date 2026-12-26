"""The files a build needs that are not on GitHub."""

import shutil

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config import default_settings


def copy_secrets(cfg, ci_dir):
    """Copy them into ci_dir.  Each time, so a new key is never missed."""
    for src, name in ((cfg.keys, default_settings.KEYS),
                      (cfg.pwhash, default_settings.PWHASH),
                      (cfg.sign_key, default_settings.SIGN_KEY),
                      (cfg.sign_pubkey, default_settings.SIGN_PUBKEY)):
        if not src.is_file():
            stop_with_error(f"{src} not found; see meta-sloth/README.md, 'Secrets for a build'")
        dst = ci_dir / name
        dst.touch(mode=0o600)
        dst.chmod(0o600)
        shutil.copyfile(src, dst)
