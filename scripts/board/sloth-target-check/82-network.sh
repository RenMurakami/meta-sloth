#!/bin/sh
# Does the wired network work?

echo "=== network"
check "r8168 loaded"            sh -c 'lsmod | grep -w r8168'
check "eth0 has IPv4"           sh -c 'ip -4 -o addr show eth0 | grep -o "inet [0-9./]*"'
check "default route"           sh -c 'ip route | grep ^default'
