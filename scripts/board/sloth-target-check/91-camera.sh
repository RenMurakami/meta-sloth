#!/bin/sh
# Is everything there for the camera?

echo "=== camera path (C6, C8)"
check "uvcvideo module installed" sh -c 'find /lib/modules/$(uname -r) -name "uvcvideo.ko*" | head -n 1'
check "uvcvideo loads"            sh -c 'modprobe uvcvideo && lsmod | grep -w uvcvideo'
info "video devices: $(ls /dev/video* 2>/dev/null | tr '\n' ' ' || echo none) (none is expected without the camera plugged in)"
info "OpenCV libs: $(ls /usr/lib/libopencv_*.so.* 2>/dev/null | xargs -n1 basename | sed 's/\.so\..*//' | sort -u | tr '\n' ' ')"
if command -v python3 >/dev/null 2>&1; then
    check "python3 cv2 imports" python3 -c 'import cv2; print(cv2.__version__)'
fi
