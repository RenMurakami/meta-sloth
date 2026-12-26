#!/bin/sh
# Does the rootfs use its whole slot?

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
