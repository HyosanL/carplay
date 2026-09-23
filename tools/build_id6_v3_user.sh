#!/bin/bash
# Run from the Windows/Ubuntu shared folder. No flashing or app installation.
set -euo pipefail
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
out="$base/id6-v3-final.sqfs"
[ ! -e "$out" ] || { echo "Refusing to overwrite $out" >&2; exit 1; }
log="$base/id6-v3-build-$(date +%Y%m%d-%H%M%S).log"
(
  echo '== Diagnostic shell tests (4 tests)'
  python3 "$base/id6-v3-tests/test_diagnostics_v3.py"
  echo '== Build with Linux mksquashfs and verify read-only kernel mount'
  sudo bash "$base/build_canbus_diag_vm.sh" "$base/id6-v3-final-tree" "$out"
  echo 'ID6_V3_UBUNTU_BUILD_OK'
  echo "Output: $out"
) 2>&1 | tee "$log"
