# Mighty Master roadmap

2026-12-30 · Windows desktop · NUX Mighty Air V2

Mighty Master owns the editor, preset library, QR conversion, device control
and device tests. It runs with its bundled Runtime on 127.0.0.1:8769.
LocalAI is an optional client. Keep startup, shutdown and data independent.

## Baseline

Revision 609ce60 includes physical and virtual channels, Master, Live Control,
A/B, preset transfer, Plug Pro and Space conversion, and panel TONE mapping
for all 13 Mighty Air models. The 94 automated tests use simulated hardware.
The measured MIDI values do not establish the audible response.

## 1. Verify controls on hardware

- Compare Twin Rvb and Jazz Clean Bright with MightyAmp. Sweep in both
  directions and log CC80 around 63/64. Record firmware, repeatability and
  any hysteresis. Keep the midpoint marked as an estimate until confirmed.
- Check physical Volume against AMP Level and the next Master adjustment.
  Verify that incoming changes do not echo or overwrite unrelated drafts.
- Revisit the reported virtual channel 7 squeal. First collect the owner's
  latest listening result. Replay the event order with mock MIDI before
  any authorized hardware session. Separate physical recall, virtual
  selection and Save to Amp. Stored Level can briefly bypass attenuation.

Exit when each observation has a reproducible record or an explicit unknown.
Add regression cases for confirmed behavior. Keep hardware writes opt-in.

## 2. Make preferences portable

- Inventory browser-only favorites, Live QR, timing, keyboard settings and
  Master. Propose versioned export and import with a preview and rollback.
- Test a clean browser profile, malformed input and stale preset references.
  Never arm Live Control, connect or send a level change on import.

Exit when a round trip preserves supported settings and leaves presets intact.

## 3. Keep the optional LocalAI integration working

- Maintain /chat links for ref, compare and save with optional output.
  Test adjusted refs, early QR restrictions and a missing catalog entry.
- Keep edits and device state in Mighty Master. Avoid automatic library
  mirroring. Document any future catalog exchange and conflict rules first.

Exit when the editor works with LocalAI stopped and card actions work with
Mighty Master started separately. Check both origins after port changes.

## 4. Prepare a portable build

Verify a clean Windows x64 installation with a writable folder, bundled
Runtime and sample data. Run dependency checks, unit tests and desktop Chrome
checks with mock MIDI. Test backup and restore separately. Exclude personal
presets, logs and device identifiers from any distributable package.

## Later, subject to demand

Extend device support only with a tester, representative QR fixtures and a
verified parameter map. Keep conversion compatibility separate from live
device support. Preserve original payloads and report unsupported settings.
