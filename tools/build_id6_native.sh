#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
output=${1:?Usage: build_id6_native.sh OUTPUT_SO}
arm-linux-gnueabihf-gcc -D_FILE_OFFSET_BITS=64 -shared -nostdlib -fPIC -ffreestanding -fno-builtin \
  -fno-stack-protector -march=armv7-a -mfpu=vfpv3-d16 -mfloat-abi=hard \
  -marm -Os -fwrapv -fvisibility=hidden -Wl,--no-undefined -o "$output" "$root/mods/native_id6.c" -lgcc
test -z "$(arm-linux-gnueabihf-nm -u "$output")"
if arm-linux-gnueabihf-readelf -d "$output" | grep -q NEEDED; then
  echo 'Unexpected runtime dependency' >&2
  exit 1
fi
echo ID6_NATIVE_HELPER_BUILD_OK
