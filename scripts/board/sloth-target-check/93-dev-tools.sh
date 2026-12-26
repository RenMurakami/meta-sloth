#!/bin/sh
# Which tools are there?  Only tells, never fails.

echo "=== dev tooling (sloth-image-dev only)"
for t in gdb strace; do
    if command -v $t >/dev/null 2>&1; then info "$t present"; else info "$t absent"; fi
done
