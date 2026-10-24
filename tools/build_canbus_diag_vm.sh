#!/bin/bash
# Run in the existing Ubuntu VM; uses fresh temporary paths, never /tmp/tree.
# Usage: bash ~/Shared/build_canbus_diag_vm.sh SOURCE_TREE OUTPUT_SQFS
set -euo pipefail
src=$(realpath -- "$1")
out=$(realpath -m -- "$2")
[ -d "$src" ] || { echo "Missing source tree: $src" >&2; exit 1; }
[ ! -e "$out" ] || { echo "Refusing to overwrite: $out" >&2; exit 1; }
scratch=$(mktemp -d /tmp/canbus-diag.XXXXXX)
echo "Build workspace retained for inspection: $scratch"
cp -a -- "$src" "$scratch/tree"
# Windows tar exports do not reliably preserve executable bits. Match the
# actual known-working r31/r36 image policy, including directories. Otherwise
# /res/bin/blink and /res/bin/lylinkapp cannot start even with identical bytes.
find "$scratch/tree" -type d -exec chmod 0770 {} +
find "$scratch/tree" -type f -exec chmod 0770 {} +
# Keep normal/selected vehicle pictures adjacent in fragment compression blocks.
sort_args=()
if [ -d "$scratch/tree/ui/id6/vehicles" ]; then
    find "$scratch/tree/ui/id6/vehicles" -name 'tile-*.jpg' -printf '%p 100\n' | sort > "$scratch/vehicle.sort"
    if [ -s "$scratch/vehicle.sort" ]; then sort_args=(-sort "$scratch/vehicle.sort"); fi
fi
mksquashfs "$scratch/tree" "$scratch/out.sqfs" -comp xz -b 131072 -Xdict-size 128K -all-root -noappend -no-progress "${sort_args[@]}"
mkdir "$scratch/mounted"
sudo -n mount -t squashfs -o loop,ro "$scratch/out.sqfs" "$scratch/mounted"
trap 'sudo -n umount "$scratch/mounted"' EXIT
# Compare every file, not only the modified library. Fail before publishing on a mismatch.
sudo -n diff -qr -- "$scratch/tree" "$scratch/mounted"
echo "KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK"
# Content-only diff misses non-executable daemons. Inspect the mounted image,
# not NTFS stat results, and also check the root inode and ownership.
checked=0
while IFS= read -r -d '' item; do
    actual=$(stat -c '%a:%u:%g' -- "$item")
    [ "$actual" = '770:0:0' ] || { echo "Invalid image permissions: $actual $item" >&2; exit 1; }
    checked=$((checked + 1))
done < <(find "$scratch/mounted" -print0)
for program in blink lylinkapp; do
    [ -f "$scratch/mounted/bin/$program" ] && [ -x "$scratch/mounted/bin/$program" ] || {
        echo "Required daemon is missing or not executable: $program" >&2; exit 1;
    }
done
echo "KERNEL_ALL_INODE_PERMISSIONS_OK: $checked entries; root:root 0770; BT and CarPlay daemons executable"
sudo -n umount "$scratch/mounted"
trap - EXIT
cp -n -- "$scratch/out.sqfs" "$out"
sha256sum "$out"
