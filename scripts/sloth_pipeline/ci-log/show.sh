#!/bin/bash
# show.sh PART: print the log of one part of a CI build; fail if that part failed.
set -e
# A log line that looks like a workflow command (::error::) must stay text.
token=$(openssl rand -hex 16)
echo "::stop-commands::$token"
cat "$1.txt"
echo "::$token::"
exit "$(cat "$1.status")"
