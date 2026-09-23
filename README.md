# zkfw

Unpack / repack toolkit for the ZKSW BMW CarPlay monitor firmware.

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
zkfw pack    <dir> <firmware.img>          # rebuild a flashable .img from <dir>
zkfw verify  <firmware.img>                # in-memory round trip, assert identical
zkfw ftu decode <file.ftu> [out.json]     # UI layout -> JSON
zkfw ftu encode <in.json> <out.ftu> --template <orig.ftu>
```

`pack` re-extracts its own output and refuses to write a mismatched image.
`ZKFW_XZ_PRESET` (default `6`) trades size for build speed.

## Format summary

- **`.img`** = 572-byte `ZKSWEV` header (magic, payload length @0x1C, SquashFS
  mirror fields @0x24–0x2C, CRC32 of header[0:0x238] @0x238) + XZ SquashFS 4.0 +
  zero pad to a 4096 multiple. The shipped superblock's first 16 bytes are blanked;
  `zkfw` restores the source image's exact blanked bytes on repack so the output is
  byte-conventional with builds the device already accepted.
- **`.ftu`** = `ZKSW` header + zlib-compressed JSON UI layout + 6-byte trailer.
  Re-encode is byte-identical to the vendor's for unchanged content (zlib level 6).

## Caveats

- The rebuilt image mirrors the vendor's structure (fragments, flags `0xC0`,
  section order) and stays well under the known-good 21,307,392-byte payload size.
- **Flashing is at your own risk.** Keep `references/Original Version 260309.img`
  as a recovery image; the box is USB-recoverable. The app `.img` has no version
  check (downgrade is fine); the canbus/MCU firmware does.
- Full-image round-trip tests are slow; run `pytest -m "not slow"` for a quick loop.
