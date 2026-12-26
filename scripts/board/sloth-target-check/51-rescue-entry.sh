#!/bin/sh
# Is the test entry of the rescue system out of the boot order?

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
