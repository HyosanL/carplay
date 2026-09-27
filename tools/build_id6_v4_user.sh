#!/bin/bash
# User-run Ubuntu step. No device flashing. Source and scripts are in this directory.
set -euo pipefail
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
out="$base/id6-v4-final.sqfs"
[ ! -e "$out" ] || { echo "Refusing to overwrite $out" >&2; exit 1; }
log="$base/id6-v4-build-$(date +%Y%m%d-%H%M%S).log"
(
  PYTHONPATH="$base${PYTHONPATH:+:$PYTHONPATH}" python3 "$base/test_diagnostics_v3.py"
  sudo bash "$base/build_canbus_diag_vm.sh" "$base/tree" "$out"
  # The wrapper rounds to 4096 bytes then adds a 0x23c (572-byte) header.
  # Enforce the limit again with zkfw wrap on the host, regardless of this check.
  bytes=$(stat -c %s "$out")
  wrapped=$(( (bytes + 4095) / 4096 * 4096 + 572 ))
  [ "$wrapped" -le 20689468 ] || { echo 'TOO_LARGE: do not wrap or install' >&2; exit 1; }
  echo ID6_V4_UBUNTU_BUILD_OK
  echo "Output: $out"
) 2>&1 | tee "$log"
