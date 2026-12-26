#!/bin/sh
# Can this board take the next update?

echo "=== OTA"
info "build    $(sed -n 's/^SLOTH_BUILD_ID = //p' /etc/buildinfo) ($(sed -n 's/^IMAGE_BASENAME = //p' /etc/buildinfo))"
# sloth-boot-ok makes this file once sloth-health passed and the slot is verified.
check "health gate passed in this boot" test -e /run/sloth-health-ok
check "running slot is good" sh -c '
    slot=$(nvbootctrl -t rootfs get-current-slot)
    nvbootctrl -t rootfs dump-slots-info | grep "^slot: $slot,.*retry_count: 3,.*status: normal"'
check "swupdate runs" systemctl is-active swupdate.service
[ ! -e /data/ota/installed-slot ] || info "an update from hawkBit waits for the next power-on, or for its report"
# Images built before signing lack this setting and accept unsigned .swu files.
check "update public key installed" sh -c '
    key=$(sed -n "s/.*public-key-file = \"\(.*\)\";/\1/p" /etc/swupdate.cfg)
    [ -s "$key" ] && echo "$key"'
# hawkBit tells the boards apart by it.  The number itself is not printed: these
# reports get copied around.
check "serial number is reported to hawkBit" sh -c '
    want=$(tr -d "\0" < /proc/device-tree/serial-number)
    have=$(sed -n "s/.*name = \"serialnumber\"; value = \"\(.*\)\".*/\1/p" /etc/swupdate.cfg)
    [ -n "$have" ] && [ "$have" = "$want" ] && echo "${#have} characters"'
