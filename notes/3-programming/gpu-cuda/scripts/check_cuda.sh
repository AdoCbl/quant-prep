#!/usr/bin/env bash
# Type-check CUDA sources (host and device passes) with clang and the stub headers in this folder.
# No CUDA toolkit or NVIDIA GPU needed; this checks syntax and types, it does not run anything.
# Usage: bash notes/3-programming/gpu-cuda/scripts/check_cuda.sh file1.cu [file2.cu ...]
here="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
status=0
for f in "$@"; do
  printf '#include "cuda_stub.h"\n' | cat - "$f" > "$tmp/check.cu"
  if clang++ -x cuda --cuda-gpu-arch=sm_80 -nocudainc -nocudalib -std=c++17 -Wall -Wextra -Werror \
       -fsyntax-only -I"$here" "$tmp/check.cu"; then
    echo "$f: OK"
  else
    echo "$f: FAILED"; status=1
  fi
done
rm -rf "$tmp"
exit $status
