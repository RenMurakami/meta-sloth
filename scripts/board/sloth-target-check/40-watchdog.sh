#!/bin/sh
# Does a hang or a kernel panic end in a reboot?

echo "=== boot robustness (a hang or panic has to end in a reboot)"
check "kernel reboots on panic" sh -c 'p=$(cat /proc/sys/kernel/panic); [ "$p" -gt 0 ] && echo "kernel.panic=$p"'
check "systemd watchdog configured" sh -c 'v=$(systemctl show -p RuntimeWatchdogUSec --value); [ -n "$v" ] && [ "$v" != "0" ] && [ "$v" != "infinity" ] && echo "RuntimeWatchdogUSec=$v"'
# RuntimeWatchdogUSec is only the configured value: systemd reports it even when
# no watchdog device exists.  A ping timestamp proves it opened the hardware
# watchdog (watchdog-tegra-t18x on Orin) and is feeding it.
info "watchdog devices: $(ls /dev/watchdog* 2>/dev/null | tr '\n' ' ')$(cat /sys/class/watchdog/watchdog0/identity 2>/dev/null)"
check "systemd is pinging the hardware watchdog" sh -c 't=$(systemctl show -p WatchdogLastPingTimestampMonotonic --value); [ -n "$t" ] && [ "$t" != "0" ] && echo "$(systemctl show -p WatchdogDevice --value) last ping $(systemctl show -p WatchdogLastPingTimestamp --value)"'
