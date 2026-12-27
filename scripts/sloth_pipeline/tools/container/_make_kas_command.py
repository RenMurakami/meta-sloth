"""The command that builds in the container."""


def make_kas_command(cfg, build_id, targets):
    """kas build of the targets, as a list of words."""
    cmd = [str(cfg.ws / "docker" / "yocto-shell.sh"), "env",
           f"SLOTH_BUILD_ID={build_id}",
           f"KAS_BUILD_DIR={cfg.in_container(cfg.build_dir)}",
           f"SLOTH_SSH_AUTHORIZED_KEYS={cfg.in_container(cfg.keys)}",
           f"SLOTH_ROOT_PASSWORD_HASH_FILE={cfg.in_container(cfg.pwhash)}",
           f"SLOTH_SWUPDATE_KEY={cfg.in_container(cfg.sign_key)}",
           f"SLOTH_SWUPDATE_PUBKEY={cfg.in_container(cfg.sign_pubkey)}"]
    if cfg.kas_work_dir:
        cmd.append(f"KAS_WORK_DIR={cfg.in_container(cfg.kas_work_dir)}")
    cmd += ["kas", "build", cfg.kas_config]
    for target in targets:
        cmd += ["--target", target]
    return cmd
