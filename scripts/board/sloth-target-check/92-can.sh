#!/bin/sh
# What is there of CAN?  Only tells, never fails.

echo "=== CAN (M3 not started: modules only)"
info "can modules loaded: $(lsmod | awk '/can/ {print $1}' | tr '\n' ' ')"
info "can interfaces: $(ip -o link show type can 2>/dev/null | awk -F': ' '{print $2}' | tr '\n' ' ')"
