#!/bin/bash
# Packaging only. Never connects to or flashes the vehicle.
set -euo pipefail
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
out="$base/id6-v5-final.sqfs"
img="$base/UI-ID6-v5-r14.img"
[ ! -e "$out" ] || { echo "Refusing to overwrite $out" >&2; exit 1; }
[ ! -e "$img" ] || { echo "Refusing to overwrite $img" >&2; exit 1; }
export PYTHONPATH="$base${PYTHONPATH:+:$PYTHONPATH}"
log="$base/id6-v5-build-$(date +%Y%m%d-%H%M%S).log"
(
  command -v mksquashfs >/dev/null || { echo 'Install squashfs-tools first' >&2; exit 1; }
  python3 "$base/verify_id6_tree.py" "$base/tree" "$base/manifest.json"
  python3 "$base/test_diagnostics_v5.py"
  sudo bash "$base/build_canbus_diag_vm.sh" "$base/tree" "$out"
  bytes=$(stat -c %s "$out")
  wrapped=$(( (bytes + 4095) / 4096 * 4096 + 572 ))
  [ "$wrapped" -le 20689468 ] || { echo 'TOO_LARGE: do not wrap or install' >&2; exit 1; }
  python3 -m zkfw wrap "$out" "$img" --max-bytes 20689468
  check=$(mktemp -d "$base/reextract.XXXXXX")
  python3 -m zkfw unpack "$img" "$check"
  python3 "$base/verify_id6_tree.py" "$check" "$base/manifest.json" --extracted
  actual=$(stat -c %s "$img")
  echo "FINAL_IMG_BYTES=$actual LIMIT_BYTES=20689468 HEADROOM_BYTES=$((20689468-actual))"
  sha256sum "$img"
  echo ID6_V5_UBUNTU_BUILD_OK
  echo "Output: $img"
) 2>&1 | tee "$log"
