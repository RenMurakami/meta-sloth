"""The checks of Gate 1: one file per topic, and CHECKS, their list.

_define_check.py says what a check is.  F2 to F5 are failures found on the board
before; meta-sloth/README.md and the machine and distro configs say why each one
matters.

To add a check: a function in the file of its topic, and its place in CHECKS.  Then
a row in the table of scripts/README.md and a test in tests/steps/test_gate1.py.
"""

from . import build_settings, login, rootfs, swu

# In the order of the report.
CHECKS = (
    swu.check_swu_files,
    swu.check_machine,
    swu.check_slots,
    rootfs.check_rootfs_archive,
    swu.check_checksums,
    swu.check_signature,
    rootfs.check_build_id,
    rootfs.show_l4t_version,
    login.check_root_password,
    login.check_ssh_keys,
    rootfs.check_update_key,
    login.check_sshd_policy,
    rootfs.check_wifi_setting,
    rootfs.check_boot_disk_rule,
    rootfs.check_hwrevision,
    build_settings.check_build_settings,
    build_settings.check_tnspec_machine,
    build_settings.check_minimal_boot,
    rootfs.check_bench_tools,
    swu.check_swu_size,
)
