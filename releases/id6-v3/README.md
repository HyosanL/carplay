# ID6 v3 verified app package

Read [current status](../../docs/id6-v3-status.md) and [handoff](../../docs/HANDOFF.md).

- `UI-OTA-ID6-F20-LCI-v3.img`: **app/UI image, not CAN firmware**.
- Size: 23,851,580 bytes.
- SHA256: `2bede252726da84f114f8485e75b09137a293f36b281e7e18bc38b8fd86966dd`.
- `manifest.json`: 1,116 payload-file SHA256 hashes.
- `ubuntu-build.log`: 4 shell tests + real Linux SquashFS kernel mount/full diff passed.
- `ID6-v3-PREVIEWS.zip`: static native-resource previews, not device screenshots.

ID6 detail UI, home 700ms power-area hold and diagnostic codes 2580/2582 included.
**Ambient-light switching and CAN update failure remain unsolved.** No version-check
bypass, CAN firmware payload or automatic flashing is included. Hardware testing pending.
Keep a known-good image and verify the device's update/recovery procedure before installing.
