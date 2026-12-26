#!/bin/sh
# Is SSH as this image wants it?

echo "=== ssh policy"
if [ -f /etc/ssh/sshd_config.d/10-sloth-hardening.conf ]; then
    info "production image: sshd hardening drop-in present"
    # root's home from /etc/passwd (/root since oe-core moved it; sshd reads
    # only that one), not a hard-coded /home/root.
    root_home=$(awk -F: '$1 == "root" {print $6}' /etc/passwd)
    check "root authorized_keys present ($root_home)" test -s "$root_home/.ssh/authorized_keys"
    check "sshd: no password auth" sh -c 'sshd -T 2>/dev/null | grep -x "passwordauthentication no"'
else
    info "dev image: no sshd hardening drop-in (expected for sloth-image-dev only)"
fi
