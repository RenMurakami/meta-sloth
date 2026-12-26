#!/bin/sh
# Can the application use the GPU?

echo "=== CUDA / TensorRT (C7)"
check "/usr/local/cuda symlink"  sh -c 'readlink /usr/local/cuda'
check "symlink target exists"    test -d /usr/local/cuda/
check "CUDA_HOME in login env"   sh -c '. /etc/profile.d/sloth-cuda.sh && echo "$CUDA_HOME"'
check "libcudart present"        sh -c 'ls /usr/local/cuda/lib*/libcudart.so.* 2>/dev/null || ls /usr/lib/libcudart.so.*'
check "libnvinfer present"       sh -c 'ls /usr/lib/libnvinfer.so.*'
check "GPU device nodes"         sh -c 'ls /dev/nvgpu/igpu0/ctrl 2>/dev/null || ls /dev/nvhost-ctrl-gpu'
if command -v trtexec >/dev/null 2>&1; then info "trtexec: $(command -v trtexec)"; else info "trtexec: not installed (on-target engine build needs the builder API or trtexec)"; fi
if command -v python3 >/dev/null 2>&1; then
    check "GPU visible to CUDA runtime" python3 - <<'PY'
import ctypes, glob, sys
libs = sorted(glob.glob('/usr/local/cuda/lib*/libcudart.so.*') + glob.glob('/usr/lib/libcudart.so.*'))
if not libs:
    sys.exit("libcudart not found")
rt = ctypes.CDLL(libs[0])
n = ctypes.c_int(0)
err = rt.cudaGetDeviceCount(ctypes.byref(n))
if err != 0 or n.value < 1:
    sys.exit(f"cudaGetDeviceCount err={err} count={n.value}")
print(f"{n.value} device(s) via {libs[0]}")
PY
else
    info "python3 not in this image: CUDA runtime check skipped (sloth-image-dev has it)"
fi
