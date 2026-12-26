#!/bin/sh
# The last lines: Gate 2 takes a report without them for a failure.

echo "=== summary: $fails FAIL"
exit $fails
