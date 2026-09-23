"""Bounded log capture and non-executing USB evidence export for the ID6 build.

Scripts are embedded in the library, so no assumption about the UI mount path is
needed. Only the known factory-code command pointers change.
"""
import shlex

START = r'''
if ! mkdir /tmp/id6-log-lock 2>/dev/null; then
  echo 'capture already running; reboot to clear a stale lock' >> /tmp/id6-log.status
  exit 0
fi
trap 'rmdir /tmp/id6-log-lock' EXIT
echo 'capture started (8 MiB maximum)' > /tmp/id6-log.status
date >> /tmp/id6-log.status
if ! command -v logcat >> /tmp/id6-log.status 2>&1; then
  echo 'ERROR: logcat unavailable' >> /tmp/id6-log.status
  exit 1
fi
[ ! -f /tmp/t113.log ] || mv /tmp/t113.log /tmp/t113.previous.log
logcat -v time 2>> /tmp/id6-log.status | head -c 8388608 > /tmp/t113.log
echo 'capture ended; repeat 2580 for another capture' >> /tmp/id6-log.status
wc -c /tmp/t113.log >> /tmp/id6-log.status
'''.strip()

EXPORT = r'''
echo 'export started' > /tmp/id6-export.status
date >> /tmp/id6-export.status
count=0
# /proc/mounts encodes spaces as \040. Preserve that backslash until printf.
while read -r dev encoded fs opts rest; do
  case "$encoded" in /mnt/usbotg|/mnt/usbotg/*|/mnt/usb1|/mnt/usb1/*|/mnt/extsd|/mnt/extsd/*) ;; *) continue;; esac
  d=$(printf '%b' "$encoded")
  out="$d/ID6-DIAG-$(date +%Y%m%d-%H%M%S)-$$"
  if ! mkdir "$out" 2>> /tmp/id6-export.status; then continue; fi
  count=$((count+1))
  report="$out/t113_diag.txt"
  (
    echo '== ID6 diagnostic v3 (read-only device inspection)'; date
    echo '== mounts'; cat /proc/mounts
    echo '== capture status'; cat /tmp/id6-log.status
    echo '== logcat availability'; command -v logcat
    echo '== processes'; ps
    echo '== tmp'; ls -l /tmp
    echo '== sensor and backlight attributes'
    for f in /sys/bus/iio/devices/iio:device*/name /sys/bus/iio/devices/iio:device*/in_illuminance* /sys/class/input/input*/name /sys/class/backlight/*/brightness /sys/class/backlight/*/actual_brightness /sys/class/backlight/*/max_brightness; do
      [ -f "$f" ] || continue
      echo "$f"; head -c 2048 "$f"; echo
    done
    echo '== kernel log'; dmesg | tail -n 300
    echo '== CAN files (hash only, no flashing)'
    for f in /mnt/usbotg/can_tk668_bmw.mce /mnt/usb1/can_tk668_bmw.mce /mnt/extsd/can_tk668_bmw.mce /mnt/extsd/temp/can_tk668_bmw.mce; do
      [ -f "$f" ] || continue
      ls -l "$f"; sha256sum "$f"
    done
  ) > "$report" 2>&1
  ok=1
  for f in /tmp/t113.log /tmp/t113.previous.log /tmp/so.log /tmp/id6-log.status; do
    if [ -f "$f" ]; then cp "$f" "$out/" 2>> "$report" || ok=0
    else echo "MISSING: $f" >> "$report"; fi
  done
  # A bounded ring-buffer snapshot is useful even if 2580 was never entered.
  if command -v logcat >/dev/null 2>&1; then
    logcat -d -v time 2>> "$report" | head -c 8388608 > "$out/logcat-snapshot.log"
  fi
  if [ ! -s "$out/t113.log" ] && [ ! -s "$out/logcat-snapshot.log" ]; then
    echo 'WARNING: no receive logs; this export alone cannot diagnose CAN' >> "$report"
  fi
  if [ "$ok" = 1 ] && [ -s "$report" ]; then
    echo 'Export finished. Check MISSING/WARNING entries in t113_diag.txt.' > "$out/EXPORT-COMPLETE.txt"
    echo "EXPORTED: $out" >> /tmp/id6-export.status
  else echo "ERROR: incomplete copy to $out" >> /tmp/id6-export.status; fi
done < /proc/mounts
[ "$count" -gt 0 ] || echo 'ERROR: no writable supported USB/SD mount found' >> /tmp/id6-export.status
sync
'''.strip()


def commands():
    return {'START': 'sh -c ' + shlex.quote(START),
            'CMD': '( sh -c ' + shlex.quote(EXPORT) + ' ) >/dev/null 2>&1 &'}
