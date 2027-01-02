# Mighty Master release notes

## 1.0.2 · 2027-01-02

- Save to Amp now counts down the 60 seconds available to confirm a channel overwrite. When time runs out, the overwrite button is disabled. Choosing another channel starts a new countdown.
- Save as now suggests "Variant" for edited variants. Existing preset names and all 77 bundled sounds are unchanged.
- Documented the physical TONE knob MIDI mapping in the repository README.
- Removed unused chat integration code, corrected the offline catalog check and made Gear Book screenshots optional in browser tests.

## 1.0.1 · 2026-12-31

- Choose Newest or A-Z across all preset library tabs. The browser remembers
  the selection. Presets without a creation date appear last under Newest.
- Removed leading numbers from 11 bundled preset titles. All 77 sounds are unchanged.

## 1.0.0 · 2026-12-31

First numbered portable release for Windows x64 and NUX Mighty Air V2.
The Windows ZIP includes the Python runtime and 77 editable presets.
See PRESET-SOURCES.txt in the ZIP for sources and contributor credits.

### December 31 rebuild

- Keep current preset on connect preserves the open preset and edits during
  manual and automatic connections. The setting is off by default.
- The Master volume focus ring clears the percentage when using arrow keys.

- The header shows firmware, battery level and a PC USB indicator.
  The battery reading refreshes five seconds after PC USB removal.
- Fixed a Windows shutdown hang after closing browser tabs and restored
  runtime marker cleanup on Ctrl+Break.

### Included

- 77 editable catalog entries with 76 distinct QR payloads, including
  11 additions from Mighty Plug. Eight early presets now use V2 copies
  with the original parameter values.
  Chris Isaac Wicked Game and Rockman man now match their source pages.
- Preset library, favorites, A/B comparison and QR transfer.
- Compatible early Mighty Plug QR imports automatically become editable
  V2 copies. A warning shows amp Level before opening the result.
- Direct QR import from Mighty Air and Mighty Plug. Experimental conversion
  from Mighty Plug Pro and Mighty Space with a preview of changes.
- Physical channel switching (1–7), Master startup limit, Live Control,
  panel synchronization, drum Style, BPM and tap tempo.
- Auto connect recalls physical channel 1 by default. Startup amp channel
  offers channels 1–7 or Current channel. Manual Connect keeps the active slot.
- Configurable startup preset and server port.

### Upgrade

Extract into a new writable folder. Follow README.txt to back up Data,
restore Presets and settings.json and verify the result before connecting.
Keep the previous installation for rollback.

### Known limitations

- Physical recall and Save to Amp may briefly expose stored Level even
  at Master zero. Start with low amp volume.
- Bright switching on Twin Rvb and Jazz Clean is approximate.
- Bluetooth requires compatible hardware. Live control targets Mighty Air V2.
  Plug Pro and Space conversion does not provide live control of those devices.
