# Mighty Master 1.0.2

Mighty Master is a portable browser editor for NUX Mighty Air V2 on Windows x64. The ZIP includes Python 3.12.16 and all runtime dependencies. You can edit presets offline. Connecting to the amp requires a compatible Bluetooth adapter.

![Mighty Master v1.0.2 with a simulated NUX Mighty Air connection, showing channel 7, the signal chain, Dual Rect controls and the preset QR code](./mighty_master.png)

## Start and stop the editor

1. Extract the ZIP into an empty, writable folder. If you are upgrading, follow **Update and restore** below before the first launch.
2. Double-click `Start-MightyMaster.bat`. Your browser opens `http://127.0.0.1:8769/` by default. Keep the server console open.
3. Open **Preset library** to choose a sound. Use **Save as...** to keep edits in your local library.
4. To quit, disconnect the amp, close the editor tabs and press `Ctrl+C` in the server console. Closing a tab alone leaves the server running.

Use one server per data folder and one editor per amp. On a fresh installation, **Favorites** starts empty. The editor can import other preferences from the browser. Saved preferences in `Data/settings.json` take priority.

## Choose what opens at startup

Open **Settings**. **Auto connect** is off by default. Changing it immediately switches which controls you can edit. Both selections are retained. Turning it on does not connect the amp until the next standalone launch.

### Auto connect off (default)

**Startup preset** is available. **Startup amp channel** is disabled. Choose the preset the editor opens locally.

- **Channel 1 (default)** opens the local snapshot of channel 1. If none exists, it opens **Default preset 1** from the catalog. If neither is available, it opens the first available preset.
- **Last used** reopens the last library preset selected in the standalone editor. Unsaved edits, temporary QR imports and live amp reads do not replace it.
- **Specific preset** opens the library entry you choose.

If the last or selected preset is missing, the editor follows the Channel 1 fallback above. Opening a local preset does not change the physical channel.

### Auto connect on

**Startup amp channel** is available. By default, **Startup preset** and its preset list are disabled. The editor opens the saved startup preset and tries to connect once.

- **Channel 1 (default)** selects physical channel 1. This also applies when upgrading from a version without this setting.
- **Channel 2** through **Channel 7** select the corresponding physical channel.
- **Current channel** keeps the channel already active on the amp.

By default, if the connection succeeds, the editor applies **Master** and replaces the local preset with the sound stored on the selected amp channel. It does not send the startup preset, overwrite a channel or enable **Live Control**.

If the amp is unavailable, the local startup preset stays open. To change this fallback, turn off **Auto connect**, choose a **Startup preset** and turn **Auto connect** back on.

### Keep current preset on connect

Enable this option in Settings to keep the open preset, unsaved edits and undo history on manual connection. With Auto connect, both startup selectors are available. The amp uses the startup channel and the editor keeps its startup preset. Master still applies. Your draft stays separate from the amp until you choose **Send to Amp**. Choose **Read current channel** to load the saved channel instead. Channel switches work as before. This option is off by default.

### Manual connection

**Connect** always uses the current amp channel, including a manual retry after a failed connection.

**Volume caution.** Keep the amp volume low. Switching physical channels or using **Save to Amp** can briefly expose the stored Level even when Master is at zero.

## Update and restore

### Update an existing installation

1. Save any drafts with **Save as...**. Turn off **Auto connect** if you want to check the update offline. Disconnect the amp, close the tabs and stop the server with `Ctrl+C`.
2. Copy the entire old `Data` folder to a dated backup outside both installations. Verify that it contains your presets and settings. Keep the old installation intact for rollback.
3. Extract the new ZIP into an empty, writable folder. Locate `Start-MightyMaster.bat` but do not launch it yet.
4. Copy only the following items from the backup into the new `Data` folder. Skip any missing items.
   - `Presets/` includes channel snapshots, converted and adapted presets, trash and all nested files.
   - `settings.json` includes favorites, startup choices, Master, the volume limit, the server port and QR preferences.
5. Check that the paths are `Data/Presets` and `Data/settings.json`. Keep the new catalog, `App` and `Runtime`. Skip `runtime.json` and temporary files. If Windows reports a conflict, check that the destination is a fresh extraction.
6. With the amp off, launch the new editor. Verify a familiar preset, favorites, startup choices, port and Master. Update your shortcuts only after verification.

### Restore a previous version

Back up any new work first. Stop the new server and run the old launcher. To restore from a backup, repeat steps 3–6 with the matching ZIP and the dated backup. To move the same version to another PC, copy the entire installation while the server is stopped.

## Import presets from other NUX devices

Use **Import QR** to choose a PNG, JPEG or WebP image. You can also drag the image into the editor or paste it with `Ctrl+V`. Use one clear QR code with a white border. Keep the original image for future use.

- **Mighty Air and Mighty Plug** — compatible QR presets open directly. If the QR matches a library entry, the editor opens that entry.
- **Mighty Plug Pro and Mighty Space** — supported QR presets open the **Convert to Mighty Air** preview. Conversion is experimental. Live device control is available only for Mighty Air V2.

### Import an early Mighty Plug QR

Mighty Master automatically converts supported early QR codes (`06 01`) to V2 (`06 02`). It changes only the version byte. The original image stays intact. The **Early QR converted to V2** warning shows the amp Level. Start with Master at 0% and raise it gradually. Sound may differ on hardware.

Choose **Cancel** to keep your current draft or **Open editable preset** to continue. If the result matches a library preset, that preset opens. For a new conversion, use **Save as...** to save it under **Converted**. Importing alone does not save a preset or send it to the amp.

### Review a Plug Pro or Space preset

1. Compare the original signal chain with the Mighty Air preview. Read **Changes to review** and check the resulting amp Level.
2. If prompted, choose an Air amp or cabinet for each missing block. A **Try** button selects a suggested model. You can choose a different model from the list. A replacement amp starts at Level 20.
3. Select **Open converted draft** to review the result in the editor. **Cancel** keeps your current draft. Start with Master at 0% and raise it gradually when listening.
4. For a new draft, click **Save as...** and enter a name. Choose **Save to Converted** if no replacement was required, or **Save to Adapted** if you chose an amp or cabinet. Find the result under **Converted** or **Adapted** in the library. Saving to the library does not write a channel to the amp.

A converted preset can sound different even when no replacement is needed. Mighty Air uses a fixed effect order and a single EFX slot. Separate EQ, unsupported effects, bypassed settings and global volume do not carry over. A custom cabinet impulse response (IR) cannot be recovered from its number.

## Use the desktop controls

### Edit presets and adjust volume

- Drag a knob vertically or use the scroll wheel. Hold `Shift` while dragging for fine adjustments. Preset controls also accept numeric input.
- Double-click a preset knob to restore its loaded value. **Undo** reverses the reset. Double-clicking **Master** leaves the volume unchanged.
- Enable **Click knobs to use arrow keys** in **Settings** to select a knob with a click or `Tab` and adjust it with the arrow keys. This option is off by default and does not affect reset.
- **Limit Master to 25% on startup** is on by default. It caps the initial volume without changing the saved value. Turn it off to restore the saved volume on the next launch. Changing this option sends no MIDI.
- Channel buttons recall physical slots 1–7. The editor applies **Master** when connecting and switching channels. **Disconnect** requests a drum stop and waits for confirmation when supported.

### Sync amp knobs

The header shows firmware and the amp's reported battery percentage next to MIGHTY AIR / V2. The editor requests a reading immediately after connection and startup channel verification and every 15 seconds thereafter. If the first reading is missing, the editor retries once after about a second. A missing reply hides the battery indicator. Disconnecting clears both readings. The lightning bolt (PC USB Connected) means Windows currently detects MIGHTY AIR USB. The icon does not confirm charging. When Windows reports PC USB removal, the editor waits five seconds before requesting a fresh reading, then resumes 15-second polling. Reconnecting during the delay cancels the extra request. A wall adapter or charge-only cable will not trigger it.

**Sync amp knobs** is on by default. While connected, the editor follows physical knob movements in the linked B draft and updates its QR code, even with **Live Control** off. **Live Control** governs edits sent from the PC.

The editor cannot read initial knob positions. Moving a knob leaves the saved channel, the A view and unrelated library presets unchanged. **Undo** groups a continuous turn into one edit. A hardware edit cancels a pending **Save to Amp** confirmation.

- **GAIN** adjusts AMP Gain.
- **TONE** adjusts Treble on Deluxe Rvb, Class A30 and Stageman, Middle on Starlift, and MidFreq on AGL and MLD. On Jazz Clean and Twin Rvb, the estimated Bright switch is off at MIDI 0–63 and on at 64–127. The exact threshold is unverified. The remaining five models use Presence. Contour is skipped.
- **DLY/RVB** follows the Mix control identified by the incoming message and preserves bypass.
- **VOLUME** adjusts AMP Level independently of the PC Master. A later Master adjustment scales the new Level.

### Control the drums

- **DRUM** follows drum level during playback. Firmware 2.3 sent no level events while stopped. The physical Start/Stop control also updates the editor button.
- Hold **DRUM STYLE** and turn **DRUM** to change the pattern.
- During playback, **TAP** sets BPM. The editor follows complete tempo messages, including pattern changes, up to 239 BPM. Missing or partial messages leave the display unchanged.

Drum events do not edit the preset or Master, send MIDI back or report the initial state on connection.

## Configure the local server

In **Settings**, enter a **Server port** from 1024 to 65535, excluding restricted ports. Select **Save port** and restart the launcher.

If the port is busy, check for an existing server. Press `Enter` to accept the suggested port, enter another port or press `Q` to quit. A temporary port applies to one launch only.

The default launcher opens a separate console. Logs show local time to the millisecond. To run without opening a browser, use `Runtime\python.exe -I -B App\launch.py --no-browser` from the installation folder. The launcher also accepts `--no-browser` in the current console, where `cmd.exe` may ask for confirmation on exit.

## Preset sources

The December 30, 2026 catalog includes 66 presets from the [Mighty Air collection](https://www.mightypatches.com/devices/nux-mighty-air-patches/) and 11 additional presets from the [Mighty Plug collection](https://www.mightypatches.com/devices/nux-mighty-plug-patches/). All 77 built-in presets are editable. Eight use V2 copies of early QR codes. Only the version byte changed. The sound has not been verified on hardware.

Default preset 5 and Blues share the same settings. A matching channel snapshot hides its numbered default in the library.

The portable ZIP includes `PRESET-SOURCES.txt` with each preset title, contributor credit and original page.

## Acknowledgments

Special thanks to **Dian Iliev (Tuntorius)**, creator of [Mightier Amp](https://github.com/tuntorius/mightier_amp). His work helped us understand how the Mighty Air communicates over Bluetooth, stores presets and encodes tempo. We drew on his MIDI control mappings, QR preset layout, tempo calculations and channel colors when building Mighty Master.

See [Mightier Amp's MIT license](Mightier-Amp-LICENSE.txt) for the original copyright and permission notice.

Special thanks to Mighty Patches for bringing all these presets together in one place. Thanks to the contributors who shared their settings.

## Physical TONE knob MIDI mapping

On Mighty Air firmware 2.3, the physical TONE knob sends different MIDI Control Change (CC) messages depending on the amp model. The table shows the editor mapping and measurements from December 29, 2026. Event counts and observed ranges vary with knob movement and sampling.

| AMP | CC | Mapped control | Events | Raw range | Distinct values |
| --- | ---: | --- | ---: | ---: | ---: |
| Deluxe Rvb | 15 | Treble | 201 | 0–127 | 94 |
| Class A30 | 15 | Treble | 124 | 0–125 | 86 |
| Dual Rect | 80 | Presence | 109 | 0–127 | 81 |
| Fireman HBE | 80 | Presence | 155 | 0–127 | 88 |
| Twin Rvb | 80 | Bright | 169 | 0–127 | 93 |
| Stageman | 15 | Treble | 169 | 0–127 | 86 |
| AGL | 80 | MidFreq | 164 | 0–127 | 86 |
| Starlift | 14 | Middle | 166 | 0–127 | 90 |
| MLD | 80 | MidFreq | 160 | 0–125 | 90 |
| Jazz Clean | 80 | Bright | 170 | 0–127 | 94 |
| Brit 800 | 80 | Presence | 163 | 0–127 | 87 |
| 1987 X 50 | 80 | Presence | 159 | 0–127 | 91 |
| DIE VH4 | 80 | Presence | 168 | 0–127 | 93 |

For Twin Rvb and Jazz Clean, the editor treats CC80 values 0–63 as Bright off and 64–127 as on. This midpoint is an estimate. The measurements capture MIDI messages and do not establish the exact switching threshold in MightyAmp.

## Developer checks

The source checkout excludes `Runtime` and `Data`. Download the [Windows x64 release ZIP](https://github.com/macle0d52/MightyMaster/releases/latest) for the bundled Python runtime and offline preset catalog.

Use the development checkout with browser dependencies and test fixtures. The portable release omits these files. Run these commands from the project root in PowerShell.

```powershell
.\Runtime\python.exe -I -B -m pip check
Set-Location App
..\Runtime\python.exe -E -s -B -m unittest discover
```

The preset reference tests verify catalog QR payloads, single-control edits and rejection of invalid or unsupported edits.

## Browser checks on Windows

These checks use Playwright and simulated device traffic. The QR conversion check requires four local QR codes in `Data/BrowserFixtures`.

From the development folder, run `Runtime\python.exe -I -B App\run_browser_checks.py check_settings check_transfer` with the browser test dependencies and Chrome installed. Supply one or more check module names without the .py extension.

To capture Gear Book screenshots, include `check_gear --gear-screenshots DIR`. By default the checks save no Gear Book screenshots.

The runner starts a loopback server inside the test process on a temporary port for each check. It uses temporary settings and saved presets, blocks real BLE connections and leaves the regular runtime marker alone. A failed check still requests shutdown and waits up to five seconds for the server thread. Use this runner for browser tests instead of launching a separate copy of the application.
