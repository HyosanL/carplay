"""Conservative, non-recursive rotation of recognized ID6 diagnostic exports."""
RETENTION=r'''
export LC_ALL=C
owned_session() {
  folder=$1
  case "$folder" in "$d"/ID6-DIAG-*) ;; *) return 1;; esac
  name=${folder##*/}; suffix=${name#ID6-DIAG-}
  case "$suffix" in ''|*[!0-9-]*) return 1;; esac
  [ -d "$folder" ] && [ ! -L "$folder" ] || return 1
  # Ownership marker for r14; tightly validated completed r13 exports migrate.
  if [ -f "$folder/.id6-owned" ] && [ ! -L "$folder/.id6-owned" ]; then
    [ "$(head -c 64 "$folder/.id6-owned")" = 'ID6-DIAGNOSTICS-v1' ] || return 1
  else
    [ -f "$folder/EXPORT-COMPLETE.txt" ] && [ -f "$folder/t113_diag.txt" ] || return 1
    case "$(head -n 1 "$folder/t113_diag.txt")" in
      '== ID6 diagnostic v5 (read-only device inspection)'*) ;; *) return 1;;
    esac
    [ "$(head -n 1 "$folder/EXPORT-COMPLETE.txt")" = 'Export finished. Check MISSING/WARNING entries in t113_diag.txt.' ] || return 1
  fi
  # Unknown files, subdirectories or links make the whole folder ineligible.
  for child in "$folder"/* "$folder"/.[!.]* "$folder"/..?*; do
    [ -e "$child" ] || [ -L "$child" ] || continue
    [ -f "$child" ] && [ ! -L "$child" ] || return 1
    case "${child##*/}" in
      .id6-owned|.id6-in-progress|EXPORT-COMPLETE.txt|t113_diag.txt|id6-rx.log|id6-rx.previous.log|t113.log|t113.previous.log|so.log|id6-log.status|logcat-snapshot.log) ;;
      *) return 1;;
    esac
  done
}
rotate_exports() {
  # 8 sessions, 128 MiB total. Reserve 32 MiB for a bounded new/updated export.
  while :; do
    sessions=0; used=0; oldest=''; current=0
    for candidate in "$d"/ID6-DIAG-*; do
      owned_session "$candidate" || continue
      sessions=$((sessions+1))
      size=$(du -sk "$candidate" | awk '{print $1}') || return 1
      case "$size" in ''|*[!0-9]*) return 1;; esac
      used=$((used+size))
      if [ "$candidate" = "$out" ]; then current=$size; continue; fi
      if [ -z "$oldest" ] && [ -f "$candidate/EXPORT-COMPLETE.txt" ] && [ ! -e "$candidate/.id6-in-progress" ]; then
        oldest=$candidate
      fi
    done
    extra=1; [ ! -d "$out" ] || extra=0
    free=$(df -Pk "$d" | awk 'END {print $4}') || return 1
    case "$free" in ''|*[!0-9]*) return 1;; esac
    # Include the current folder too: legacy larger files can remain when their
    # source is absent on refresh. Reserve additional space conservatively.
    if [ $((sessions+extra)) -le 8 ] && [ $((used+32768)) -le 131072 ] && [ "$free" -ge 40960 ]; then
      return 0
    fi
    [ -n "$oldest" ] || { echo 'ERROR: rotation blocked; no safe completed export to delete' >> /tmp/id6-export.status; return 1; }
    # Revalidate the exact direct child. Never recurse or delete unrelated files.
    owned_session "$oldest" || return 1
    [ "$oldest" != "$out" ] && [ ! -e "$oldest/.id6-in-progress" ] || return 1
    for child in "$oldest"/* "$oldest"/.[!.]* "$oldest"/..?*; do
      [ -e "$child" ] || continue
      rm -f "$child" || return 1
    done
    rmdir "$oldest" || return 1
    echo "ROTATED: $oldest" >> /tmp/id6-export.status
  done
}
'''
