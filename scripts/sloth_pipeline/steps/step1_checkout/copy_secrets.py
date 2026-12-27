"""The files a build needs that are not on GitHub."""

import shutil


def copy_secrets(cfg, ci_dir):
    """Copy them into ci_dir.  Each time, so a new key is never missed."""
    for src, name in cfg.need_secret_files():
        dst = ci_dir / name
        dst.touch(mode=0o600)
        dst.chmod(0o600)
        shutil.copyfile(src, dst)
