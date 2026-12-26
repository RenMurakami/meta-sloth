#!/bin/sh
# Run by SWUpdate at the end of an update, before the slot switch is armed.
#
# The ESP holds the only copy of L4TLauncher.  Without it neither slot nor the
# rescue system starts, and in the car the power can go away at any time.  So
# the update unpacks its copy into RAM first (sw-description), and the ESP is
# written only if that copy is a different one, that is after a BSP change.
NEW="${NEW:-/run/sloth-esp}"
ESP="${ESP:-/boot/efi}"
file=EFI/BOOT/bootaa64.efi

[ -s "$NEW/$file" ] || { echo "sloth-esp-install: no $file in the update"; exit 1; }

if cmp -s "$NEW/$file" "$ESP/$file"; then
    echo "sloth-esp-install: L4TLauncher is unchanged, the ESP stays as it is"
else
    # Write it next to the old one, then swap the names: the old file stays
    # complete until the new one is.
    echo "sloth-esp-install: installing a new L4TLauncher"
    mkdir -p "$ESP/EFI/BOOT" &&
        cp "$NEW/$file" "$ESP/$file.new" && sync &&
        cmp -s "$NEW/$file" "$ESP/$file.new" &&
        mv "$ESP/$file.new" "$ESP/$file" && sync ||
        { rm -f "$ESP/$file.new"; exit 1; }
fi
rm -rf "$NEW"
