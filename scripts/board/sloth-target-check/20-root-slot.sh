#!/bin/sh
# Does the board run from slot A or B of its boot disk?

echo "=== boot disk and A/B slot"
# The root must be one of the two rootfs slots of the disk the machine config
# boots from (TNSPEC_BOOTDEV), as named by sloth-bootdisk.  This works for
# both the SD machine and the NVMe machine.
app=$(readlink -f /dev/disk/sloth-boot/APP 2>/dev/null)
app_b=$(readlink -f /dev/disk/sloth-boot/APP_b 2>/dev/null)
if [ -n "$app" ] && [ "$root" = "$app" ]; then
    pass "root is APP (slot A) of the boot disk: $root"
elif [ -n "$app_b" ] && [ "$root" = "$app_b" ]; then
    pass "root is APP_b (slot B) of the boot disk: $root"
else
    fail "root $root is neither sloth-boot/APP (${app:-missing}) nor APP_b (${app_b:-missing})"
fi
case "$root" in
    /dev/nvme*)   info "boot disk: NVMe" ;;
    /dev/mmcblk*) info "boot disk: SD card" ;;
esac
if command -v nvbootctrl >/dev/null 2>&1; then
    info "nvbootctrl current rootfs slot: $(nvbootctrl -t rootfs get-current-slot 2>&1)"
    nvbootctrl -t rootfs dump-slots-info 2>&1 | sed 's/^/INFO    /'
fi
