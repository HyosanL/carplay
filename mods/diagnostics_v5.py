"""No logcat dependency for RX; export supports documented usb1/2/3 mounts."""
import shlex
from mods.diagnostics_v3 import EXPORT as V3_EXPORT
from mods.diagnostic_retention import RETENTION

LOCK=r'''
umask 077
mkdir /tmp/id6-control.lock 2>/dev/null || exit 0
trap 'rmdir /tmp/id6-control.lock' EXIT
'''.strip()

START=LOCK+r'''
rm -f /tmp/id6-rx-enabled
# Allow an already-entered synchronous RX write to close before rotation.
sleep 1
if [ -f /tmp/id6-rx.log ]; then mv -f /tmp/id6-rx.log /tmp/id6-rx.previous.log; fi
: > /tmp/id6-rx.log
token="$(date +%Y%m%d-%H%M%S)-$$"
printf '%s\n' "$token" > /tmp/id6-session
printf '%s\n' "$token" > /tmp/id6-rx-enabled
echo 'ID6 r14: recording; 4 MiB maximum; 600 second automatic stop' > /tmp/id6-log.status
date >> /tmp/id6-log.status
# Session token prevents an older watchdog from stopping a newer capture.
(
  elapsed=0
  while :; do
    sleep 5
    elapsed=$((elapsed+5))
    [ "$(cat /tmp/id6-rx-enabled 2>/dev/null)" = "$token" ] || exit 0
    bytes=$(wc -c < /tmp/id6-rx.log 2>/dev/null) || bytes=0
    reason=''
    # The native hook reserves space for one maximum-sized record and stops
    # before 4 MiB. Stop the session near that boundary rather than keep polling.
    [ "$bytes" -lt 4181984 ] || reason='size limit'
    [ "$elapsed" -lt 600 ] || reason='600 second timeout'
    [ -n "$reason" ] || continue
    mkdir /tmp/id6-control.lock 2>/dev/null || continue
    if [ "$(cat /tmp/id6-rx-enabled 2>/dev/null)" = "$token" ]; then
      rm -f /tmp/id6-rx-enabled
      printf 'ID6 r14: stopped automatically: %s; use 2582 to export\n' "$reason" > /tmp/id6-log.status
    fi
    rmdir /tmp/id6-control.lock
    exit 0
  done
) </dev/null >/dev/null 2>&1 &
'''

STOP=LOCK+r'''
if [ -f /tmp/id6-rx-enabled ]; then
  rm -f /tmp/id6-rx-enabled
  echo 'ID6 r14: stopped by 2582' > /tmp/id6-log.status
fi
sleep 1
'''

EXPORT='umask 077\n'+V3_EXPORT.replace(
    '/mnt/usbotg|/mnt/usbotg/*|/mnt/usb1|/mnt/usb1/*|/mnt/extsd|/mnt/extsd/*',
    '/mnt/usbotg|/mnt/usbotg/*|/mnt/usb[0-9]*|/mnt/usb[0-9]*/*|/mnt/extsd|/mnt/extsd/*|/media/*|/run/media/*'
).replace('ID6 diagnostic v3','ID6 diagnostic v5').replace(
    'for f in /tmp/t113.log /tmp/t113.previous.log /tmp/so.log /tmp/id6-log.status;',
    'for f in /tmp/id6-rx.log /tmp/t113.log /tmp/t113.previous.log /tmp/so.log /tmp/id6-log.status;'
).replace(
    'if [ ! -s "$out/t113.log" ] && [ ! -s "$out/logcat-snapshot.log" ]; then',
    'if [ ! -s "$out/id6-rx.log" ] && [ ! -s "$out/t113.log" ] && [ ! -s "$out/logcat-snapshot.log" ]; then'
).replace(
    'if command -v logcat >/dev/null 2>&1; then\n    logcat -d -v time',
    'if command -v logcat >/dev/null 2>&1 && command -v timeout >/dev/null 2>&1; then\n    timeout 5 logcat -d -v time'
).replace(
    '/mnt/usb1/can_tk668_bmw.mce',
    '/mnt/usb1/can_tk668_bmw.mce /mnt/usb2/can_tk668_bmw.mce /mnt/usb3/can_tk668_bmw.mce'
)

# One bounded export folder per session; repeated 2582 refreshes that folder.
# Rotate only recognized completed exports, never arbitrary USB contents.
EXPORT=EXPORT.replace('count=0', '''count=0
[ -s /tmp/id6-session ] || date +%Y%m%d-%H%M%S-$$ > /tmp/id6-session
session=$(cat /tmp/id6-session)
case "$session" in ''|*[!0-9-]*) echo 'ERROR: invalid session' >> /tmp/id6-export.status; exit 1;; esac''').replace(
    'out="$d/ID6-DIAG-$(date +%Y%m%d-%H%M%S)-$$"\n  if ! mkdir "$out" 2>> /tmp/id6-export.status; then continue; fi',
    '''out="$d/ID6-DIAG-$session"
  [ ! -L "$out" ] || continue
  if [ -e "$out" ]; then owned_session "$out" || continue; fi
  rotate_exports || continue
  [ -d "$out" ] || mkdir "$out" 2>> /tmp/id6-export.status || continue
  echo ID6-DIAGNOSTICS-v1 > "$out/.id6-owned"
  : > "$out/.id6-in-progress"
  rm -f "$out/EXPORT-COMPLETE.txt"''').replace(
    'for f in /tmp/id6-rx.log ', 'for f in /tmp/id6-rx.log /tmp/id6-rx.previous.log '
).replace('cp "$f" "$out/"', 'head -c 4194304 "$f" > "$out/${f##*/}"')
EXPORT=RETENTION+'\n'+EXPORT.replace('d=$(printf \'%b\' "$encoded")',
    'd=$(printf \'%b\' "$encoded")\n  d=$(CDPATH= cd -- "$d" && pwd -P) || continue'
).replace('head -c 8388608','head -c 4194304').replace(
    ') > "$report" 2>&1', ') 2>&1 | head -c 262144 > "$report"'
).replace('echo "EXPORTED: $out"', 'rm -f "$out/.id6-in-progress"\n    echo "EXPORTED: $out"')
assert 'rotate_exports || continue' in EXPORT and 'out="$d/ID6-DIAG-$session"' in EXPORT


def commands():
    # Immediately export a status snapshot on 2580 too: observable even without RX.
    return {'START':'( sh -c '+shlex.quote(START+'\n'+EXPORT)+' ) >/dev/null 2>&1 &',
            'CMD':'( sh -c '+shlex.quote(STOP+'\n'+EXPORT)+' ) >/dev/null 2>&1 &'}
