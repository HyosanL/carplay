# zkfw

Unpack / repack toolkit for the ZKSW BMW CarPlay monitor firmware.

## 다른 PC / Codex에서 이어가기 — 여기부터

현재 브랜치: `codex/canbus-update-investigation` (main은 예전 상태).
**[인수인계 문서](docs/HANDOFF.md)** → [r14 최신 배포/재개 방법](docs/id6-r14-release.md) 순서로 읽는다.
검증된 이미지·미리보기·manifest는 [`releases/id6-v5-r14/`](releases/id6-v5-r14/)에 있다.
**전조등 지연/조도 연동은 아직 미해결. r14는 ID6 UI·화면 끄기·순환 로그 진단용이다.**

```sh
python -m pip install -e ".[dev]" -r requirements-dev.txt
python -m tools.bootstrap_workspace
```

**Approved F20 LCI design, revision 2:**
[`docs/id6-approved-v2.md`](docs/id6-approved-v2.md) — native main/subpage implementation
and 20 resource-based previews. Supersedes the first ID6-style visual design below.

Latest OTA-based ID6-inspired F20 diagnostic build (4-column main menu, native subpage
skin, screen-off and CAN RX logs):
[`docs/id6-ota-release-20260923.md`](docs/id6-ota-release-20260923.md).

Current CAN-update findings, diagnostic image, and device log instructions:
[`docs/canbus-investigation-2026-09-23.md`](docs/canbus-investigation-2026-09-23.md).

Full design + reverse-engineering notes:
[`docs/superpowers/specs/2026-08-31-zkfw-toolkit-and-monitor-mods-design.md`](docs/superpowers/specs/2026-08-31-zkfw-toolkit-and-monitor-mods-design.md).

## Install (editable, for development)

```
python -m pip install -e ".[dev]"
```

Runtime code is pure standard library. `pytest` + `PySquashfsImage` are test-only.

## Commands

```
zkfw unpack  <firmware.img> <dir>          # extract the root filesystem
zkfw pack    <dir> <firmware.img>          # round-trip experiments only; NOT for flashing
zkfw wrap    <real-mksquashfs.sqfs> <firmware.img>  # flash-image packaging
zkfw verify  <firmware.img>                # in-memory round trip, assert identical
zkfw ftu decode <file.ftu> [out.json]     # UI layout -> JSON
zkfw ftu encode <in.json> <out.ftu> --template <orig.ftu>
```

`pack` re-extracts its own output and refuses to write a mismatched image.
`ZKFW_XZ_PRESET` (default `6`) trades size for build speed.

## Format summary

- **`.img`** = 572-byte `ZKSWEV` header (magic, payload length @0x1C, SquashFS
  mirror fields @0x24–0x2C, CRC32 of header[0:0x238] @0x238) + XZ SquashFS 4.0 +
  zero pad to a 4096 multiple. The shipped superblock's first 16 bytes are an MD5 seal;
  `zkfw` recomputes it over the rebuilt payload. Copying the source seal causes rejection.
- **`.ftu`** = `ZKSW` header + zlib-compressed JSON UI layout + 6-byte trailer.
  Re-encode is byte-identical to the vendor's for unchanged content (zlib level 6).

## Caveats

- Build flashable filesystems with real `mksquashfs` and kernel-mount-check them.
  The local Python writer passed reader round trips but failed the prior kernel mount test.

- Historical size comparisons refer to earlier builds; v3 is 23,851,580 bytes.
  Do not treat the old payload size as a proven device partition limit.
- **Flashing is at your own risk.** Keep `references/Original Version 260309.img`
  as a recovery reference. Confirm the device's actual recovery procedure before use.
  No current-version comparison was found in the inspected app-side CAN start path;
  the CAN/MCU bootloader's checks and refusal status meanings are NOT established.
- Full-image round-trip tests are slow; run `pytest -m "not slow"` for a quick loop.
