#!/bin/sh
# What runs here?  Only tells, never fails.

echo "=== identity"
info "kernel   $(uname -r)"
info "image    $(grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release | tr '\n' ' ')"
info "uptime   $(uptime)"
