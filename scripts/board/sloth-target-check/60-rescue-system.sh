#!/bin/sh
# Is there a rescue system for the day both slots fail?

echo "=== rescue system (recovery partition)"
# On the NVMe machine the recovery partition holds sloth-rescue-image, an
# Android boot image that L4TLauncher boots when both rootfs slots are
# unbootable.  Only a full flash writes it; an OTA does not.
rec=$(readlink -f /dev/disk/sloth-boot/recovery 2>/dev/null)
case "$root" in
    /dev/nvme*)
        if [ -b "$rec" ]; then
            info "recovery partition: $rec, $(( $(cat /sys/class/block/${rec##*/}/size) / 2048 )) MiB"
            magic=$(dd if="$rec" bs=8 count=1 2>/dev/null)
            if [ "$magic" = "ANDROID!" ]; then
                pass "recovery holds a boot image (the rescue system)"
            else
                fail "recovery partition is empty: no rescue system if both slots fail"
            fi
        else
            fail "no recovery partition on the boot disk"
        fi
        ;;
    *)
        info "not booted from the NVMe: rescue system not checked"
        ;;
esac
