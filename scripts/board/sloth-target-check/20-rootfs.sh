#!/bin/sh
# Does the board run from slot A or B of its boot disk, and does the rootfs fill it?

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

# growfs (base-files bbappend) or the OTA's diskformat should leave ext4
# covering the whole slot.  df reports a few percent less than the partition
# because of ext4 metadata.
part_bytes=$(awk '{print $1 * 512}' "/sys/class/block/$(basename "$root")/size" 2>/dev/null)
fs_kb=$(df -k / | awk 'NR==2 {print $2}')
if [ -n "$part_bytes" ] && awk -v f="$fs_kb" -v p="$part_bytes" 'BEGIN { exit !(f * 1024 >= 0.9 * p) }'; then
    pass "rootfs fills its slot: $(awk -v f="$fs_kb" -v p="$part_bytes" 'BEGIN { printf "%.1f GiB filesystem on a %.1f GiB partition", f / 1048576, p / 1073741824 }')"
else
    fail "rootfs does not fill its slot (growfs?): filesystem ${fs_kb} KiB, partition ${part_bytes:-?} bytes"
fi
info "root usage $(df -h / | awk 'NR==2 {print $3 " used, " $4 " free of " $2}')"
