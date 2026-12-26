#!/bin/sh
# Do all services run?

echo "=== systemd"
failed=$(systemctl --failed --no-legend --plain 2>/dev/null)
if [ -z "$failed" ]; then pass "no failed units"; else fail "failed units: $(echo "$failed" | awk '{print $1}' | tr '\n' ' ')"; fi
info "$(systemd-analyze 2>/dev/null | head -n 1)"
systemd-analyze blame 2>/dev/null | head -n 5 | sed 's/^/INFO    blame /'
