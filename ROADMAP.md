# Mighty Master roadmap

Windows x64 desktop · NUX Mighty Air V2 · 2026-12-30

## 1.0.0 scope

The portable editor runs independently on loopback, default port 8769.
See README.md for installation and rollback and CHANGELOG.md for release notes.

- Edit and compare presets, manage favorites, transfer QR presets and
  convert supported Plug Pro and Space settings.
- Recall physical or virtual channels, adjust Master, use Live Control,
  sync panel knobs across 13 amp models and control drum tempo and style.
- Keep settings and favorites in Data/settings.json. Store user presets
  and channel snapshots under Data/Presets. Channel 1 is the default.
- Auto connect is off by default. When enabled, attempt once on standalone
  startup. Skip direct preset links and embedded cards. Apply Master on
  connection without sending the startup preset. Keep preset writes explicit.
- Keep LocalAI optional. Guitar Tone can open presets and save dialogs
  using the active port. No automatic library mirroring.

## Verification history

The laptop check covered startup, switching presets and changing the port.
Update and restore checks used synthetic user data. Chrome checks used
simulated MIDI. Hardware checks covered Auto connect, Style and BPM feedback,
physical Volume and the approximate Bright transition on two models.
LocalAI checks covered standalone operation, 68 catalog references, A/B,
saving and reloading. Master of Puppets defaults to Rhythm.

## Follow-up checks

- Test the release ZIP on clean Windows x64 in a writable folder. Check
  double-click startup, browser launch, Ctrl+C shutdown and port reuse.
- Optionally open a fresh Guitar Tone card after restarting the editor.
  Existing cards retain their original URLs.
- Keep Bright at the estimated 63/64 boundary on Twin Rvb and Jazz Clean.
  Measure the exact threshold and hysteresis if needed. See TONE_SWEEP.md.
- Monitor the earlier virtual channel 7 squeal. No recurrence reported
  on December 30. If it returns, record mode and event sequence and replay
  with mock MIDI before hardware testing. The cause is unknown.
- Before wider distribution, review third-party rights and prepare a
  sample catalog without personal material. Keep private builds local.

## Future device support

Require a tester, representative QR fixtures and a verified parameter map.
Conversion support alone does not establish live device compatibility.
Preserve original payloads and report unsupported settings.
