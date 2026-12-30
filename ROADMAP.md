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

## 1. Hardware checks completed on 2026-12-30

- Bright switched near the TONE midpoint in MightyAmp for Twin Rvb and
  Jazz Clean. Keep the estimated 63/64 boundary. Exact threshold and
  hysteresis remain unmeasured. See TONE_SWEEP.md.
- Verified physical Volume through the editor BLE handler on channel 5.
  Level 5 left Master at 25%. Master 20% sent CC81=1 and Master 0% sent
  CC81=0. No feedback observed. Stored channel bytes matched. Mock MIDI
  covered draft preservation. No listening test.
- Monitor the earlier virtual channel 7 squeal. On 2026-12-30 Ilia reported
  no recurrence during channel switching. The cause remains unconfirmed.
  If it returns, record the switching mode and event sequence, then replay
  with mock MIDI before hardware testing. Stored Level can briefly bypass
  attenuation during physical recall or Save to Amp.

Keep hardware writes opt-in.

## 2. Portable preferences

Keep favorite slugs and editor preferences in Data/settings.json. Migrate
from the standalone browser on first use. Copy Data with the application.
No separate import or export UI. Never connect or send MIDI on startup.

## 3. Optional LocalAI integration — completed 2026-12-30

Verified standalone startup with LocalAI stopped and live Guitar Tone chat
with Qwen on port 3000 and Mighty Master on 8769. Checked all 68 shared
catalog references, adjusted presets, A/B, save and reload, output labels,
early QR restrictions and missing references. Master of Puppets defaults
to Rhythm. The user can override the section when saving.

Keep edits and device state in Mighty Master. No automatic library mirroring.
Recheck both origins after port changes.

## 4. Prepare a portable build

Verify a clean Windows x64 installation with a writable folder, bundled
Runtime and sample data. Run dependency checks, unit tests and desktop Chrome
checks with mock MIDI. Test backup and restore separately. Exclude personal
presets, logs and device identifiers from any distributable package.

## Later, subject to demand

Extend device support only with a tester, representative QR fixtures and a
verified parameter map. Keep conversion compatibility separate from live
device support. Preserve original payloads and report unsupported settings.
