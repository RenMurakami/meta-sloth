#!/bin/sh
# Are /data and /rec there, from the right disk?

echo "=== storage (/data, /rec, OTA staging)"
# Both must come from the boot disk: another disk with a Sloth layout carries
# the same labels (recipes-core/sloth-data/files/data.mount).
for m in /data:sloth-data /rec:sloth-rec; do
    dir=${m%%:*}; part=${m#*:}
    src=$(readlink -f "$(findmnt -n -o SOURCE "$dir" 2>/dev/null)" 2>/dev/null)
    want=$(readlink -f "/dev/disk/sloth-boot/$part" 2>/dev/null)
    if [ -z "$src" ]; then
        fail "$dir not mounted"
    elif [ "$src" != "$want" ]; then
        fail "$dir is $src, not the boot disk's $part (${want:-missing})"
    else
        pass "$dir mounted from the boot disk ($src): $(df -h "$dir" | awk 'NR==2 {print $2 " total, " $4 " free"}')"
    fi
done
check "/data/ota exists (OTA staging)" test -d /data/ota
info "/data/ota holds: $(ls -A /data/ota 2>/dev/null | tr '\n' ' ')(empty between updates)"
