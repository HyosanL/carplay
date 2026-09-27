# Continuation instructions

Read `docs/HANDOFF.md` FIRST, then `docs/id6-v3-status.md` and
`docs/canbus-investigation-2026-09-23.md`. Respond to the user in Korean.

- Primary objective is immediate ambient-light-based switching on BMW F20, NOT
  delayed headlight switching. This is NOT solved in v3. Do not report it fixed.
- Latest validated app artifact and hashes are in `releases/id6-v5-r14/`.
  Ubuntu packaging and emulation tests passed; physical installation is unverified.
- Read `docs/id6-r14-release.md` for the latest UI and rotating-log behavior.
  2580 starts a fresh session; 2582 stops/exports. Only recognized completed ID6
  exports rotate at 8 sessions/128MiB; unrelated and incomplete files are protected.
- Seller-confirmed stock CAN firmware also stalled at 0%. No actual device RX logs
  have been received. Do not assume date/version mismatch or bypass refusal ACKs.
- Preserve the approved F20 LCI ID6 UI, community routes, screen-off and logging.
  Old documentation is historical; the handoff/status documents take precedence.
- On a new clone run `python -m tools.bootstrap_workspace` before builds/tests.
  Python >=3.12; install `.[dev]` and `requirements-dev.txt` from the repository root.
- Flashable images MUST use actual Linux mksquashfs (xz, 128KiB) and a read-only
  kernel mount/full-tree comparison, then `zkfw wrap` and final extraction/hash check.
  Never use `zkfw pack` as a substitute for deployment. Never flash automatically.
- Keep device logs local under ignored `build/device-logs/`; redact personal data
  before uploading. Do not add VM passwords, credentials or whole VM disks.
- GitHub remote reads/branch/PR operations use the GitHub connector by default.
  Local Git is for local status/diff/log/commits. Explain before authenticated
  Git/gh fallback when a connector cannot do the requested operation.
- Do not merge into main, force-push or overwrite unrelated changes without request.
