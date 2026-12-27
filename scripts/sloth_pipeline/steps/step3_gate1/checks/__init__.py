"""The checks of Gate 1: one file each, and CHECKS, their list.

Each file has the name of its function, and _define_check.py says what a check is.
F2 to F5 are failures found on the board before; meta-sloth/README.md and the
machine and distro configs say why each one matters.

To add a check: a new file here, and its function in CHECKS.  Then a row in the
table of scripts/README.md and a test in tests/test_gate1.py.
"""

from .check_boot_disk_rule_exists import check_boot_disk_rule_exists
from .check_build_settings_are_readable import check_build_settings_are_readable
from .check_file_checksums import check_file_checksums
from .check_full_boot_chain_is_built import check_full_boot_chain_is_built
from .check_hwrevision_names_our_machine import check_hwrevision_names_our_machine
from .check_image_is_from_this_build import check_image_is_from_this_build
from .check_no_bench_tools import check_no_bench_tools
from .check_our_ssh_key_is_installed import check_our_ssh_key_is_installed
from .check_our_update_key_is_installed import check_our_update_key_is_installed
from .check_root_has_password import check_root_has_password
from .check_rootfs_is_readable import check_rootfs_is_readable
from .check_ssh_is_locked_down import check_ssh_is_locked_down
from .check_swu_has_all_files import check_swu_has_all_files
from .check_swu_is_for_our_machine import check_swu_is_for_our_machine
from .check_swu_is_signed_by_us import check_swu_is_signed_by_us
from .check_swu_writes_to_boot_disk import check_swu_writes_to_boot_disk
from .check_uefi_will_accept_firmware import check_uefi_will_accept_firmware
from .check_wifi_setting_file_exists import check_wifi_setting_file_exists
from .compare_swu_size_with_last_build import compare_swu_size_with_last_build
from .show_l4t_version import show_l4t_version

# In the order of the report.
CHECKS = (
    # The .swu as SWUpdate sees it.
    check_swu_has_all_files,
    check_swu_is_for_our_machine,
    check_swu_writes_to_boot_disk,
    check_rootfs_is_readable,
    check_file_checksums,
    check_swu_is_signed_by_us,
    # Files in the rootfs.
    check_image_is_from_this_build,
    show_l4t_version,
    check_root_has_password,
    check_our_ssh_key_is_installed,
    check_our_update_key_is_installed,
    check_ssh_is_locked_down,
    check_wifi_setting_file_exists,
    check_boot_disk_rule_exists,
    check_hwrevision_names_our_machine,
    # What the build recorded.
    check_build_settings_are_readable,
    check_uefi_will_accept_firmware,
    check_full_boot_chain_is_built,
    check_no_bench_tools,
    compare_swu_size_with_last_build,
)
