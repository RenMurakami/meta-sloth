#!/bin/sh
# Does UEFI try the NVMe first, and never the test entry of the rescue system?

echo "=== UEFI boot order"
# The NVMe machine needs the NVMe first, ahead of USB, an SD card, network
# boot and the UEFI shell.  UEFI sorts the order only once
# (conf/machine/sloth-orin-nano-nvme.conf), so it is checked on the board.  The rescue
# system is not a boot entry of its own: L4TLauncher on the NVMe falls back to
# the recovery partition (see "rescue system" below).
if command -v efibootmgr >/dev/null 2>&1; then
    efibootmgr 2>/dev/null | grep -E '^(BootCurrent|BootOrder)' | sed 's/^/INFO  /'
    classes=$(efibootmgr -v 2>/dev/null | awk '
        /^BootOrder:/ { n = split($2, order, ","); next }
        /^Boot[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]/ {
            id = substr($1, 5, 4); c = "other"
            if ($0 ~ /NVMe\(/) c = "nvme"
            else if ($0 ~ /SD\(/) c = "sd"
            else if ($0 ~ /USB\(/) c = "usb"
            else if ($0 ~ /MAC\(|IPv4\(|IPv6\(|Uri\(/) c = "net"
            else if ($0 ~ /[Ss]hell/) c = "shell"
            cls[id] = c
        }
        END {
            # No "s (...)": busybox awk reads a name before "(" as a call.
            s = ""; sep = ""
            for (i = 1; i <= n; i++) {
                c = "?"; if (order[i] in cls) c = cls[order[i]]
                s = s sep c; sep = ","
            }
            print s
        }')
    info "boot order by device: $classes"
    case "$root" in
        /dev/nvme*)
            if echo "$classes" | grep -Eq '^nvme(,|$)'; then
                pass "the NVMe is first in the boot order"
            else
                fail "the first boot entry is not the NVMe: $classes (reorder with efibootmgr -o)"
            fi
            ;;
    esac
else
    info "efibootmgr not installed: boot order not checked"
fi

# The rescue test entry ("bootmode=recovery", made with efibootmgr -C) is
# meant for BootNext only.  In BootOrder it would start the rescue system
# on every boot.
rescue_ids=$(efibootmgr 2>/dev/null | sed -n 's/^Boot\([0-9A-Fa-f]\{4\}\)\*\{0,1\} Sloth rescue.*/\1/p')
order=",$(efibootmgr 2>/dev/null | sed -n 's/^BootOrder: //p'),"
for id in $rescue_ids; do
    case "$order" in
        *",$id,"*) fail "rescue test entry Boot$id is in BootOrder: every boot would start the rescue system (efibootmgr -o without it)" ;;
        *) info "rescue test entry Boot$id (BootNext only, not in BootOrder)" ;;
    esac
done
