#!/bin/sh
# Does the log of this boot have errors nobody knows?

echo "=== errors in the log (this boot)"
# Every line at priority err or worse fails, except these known ones:
# - optee: OP-TEE itself starts; only its FF-A bus variant is not available.
# - Could not connect, Timeout: SWUpdate cannot reach hawkBit (get: poll, PUT:
#   board data).  Always once per boot, before Tailscale is up, and whenever the
#   network or the server is down.  It tries again later.
# - stored update state: SWUpdate looks for the last result in the bootloader
#   environment, which this board does not use; sloth-ota-report reports it.
errors=$(journalctl -q -b -p err -o short-monotonic --no-pager 2>&1 | grep -v \
    -e "Driver 'optee' was unable to register with bus_type 'arm_ffa'" \
    -e "Channel [A-Za-z]* operation failed (7): 'Could not connect to server'" \
    -e "Channel [A-Za-z]* operation failed (28): 'Timeout was reached'" \
    -e "Cannot read stored update state")
if [ -z "$errors" ]; then
    pass "no unexpected errors"
else
    fail "unexpected errors: $(echo "$errors" | wc -l)"
    echo "$errors" | head -n 20 | sed 's/^/INFO    /'
fi
