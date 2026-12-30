# Mighty Master 1.0.0

Personal browser edition for NUX Mighty Air V2 on Windows x64.

## Acknowledgments

Special thanks to **Dian Iliev (Tuntorius)**, creator of
[Mightier Amp](https://github.com/tuntorius/mightier_amp). His work helped
us understand how the Mighty Air communicates over Bluetooth, stores presets
and encodes tempo. We drew on his MIDI control mappings, QR preset layout,
tempo calculations and channel colors when building Mighty Master.

See [Mightier Amp's MIT license](Mightier-Amp-LICENSE.txt) for the original
copyright and permission notice.

Special thanks to Mighty Patches for bringing all these presets together in one place. Thanks to the contributors who shared their settings.

## Preset sources

The December 30, 2026 catalog includes 66 presets from the
[Mighty Air collection](https://www.mightypatches.com/devices/nux-mighty-air-patches/)
and 11 additional presets from the
[Mighty Plug collection](https://www.mightypatches.com/devices/nux-mighty-plug-patches/).
All 77 built-in presets are editable. Eight use V2 copies of early QR
codes. Only the version byte changed. The sound has not been verified on
hardware.
Default preset 5 and Blues share the same settings. A matching channel
snapshot hides its numbered default in the library.

The portable ZIP includes PRESET-SOURCES.txt
with each preset title, contributor credit and original page.

## Update a portable installation without losing presets

Use a new folder for each update. Keep the old folder intact for rollback.

1. In the old editor, use Save as... for any draft you want to keep.
   Turn off Auto connect before backing up if you want to verify the update offline.
   Disconnect the amp, close the editor tabs and press Ctrl+C in the
   server console. Closing the browser alone leaves the server running.
2. Copy the entire old Data folder to a separate dated backup outside
   both installations. Check that the backup opens and contains your
   presets and settings. Keep this backup even after the update.
3. Extract the new ZIP into an empty, writable folder. Find the new
   Start-MightyMaster.bat. Do not run it yet.
4. Copy the following items from the backup into the new Data folder
   beside that BAT. Skip any items that do not exist in your backup.

   - Presets/ (entire folder, including MightyAir channel snapshots,
     Converted, Adapted, Trash and all nested files)
   - settings.json (favorites, Master, startup limit, server port,
     Live QR and other preferences)

   The result should be Data/Presets and Data/settings.json, never
   Data/Data/Presets. Keep the new catalog, App and Runtime.
   Do not transfer runtime.json or temporary files. If Windows reports
   a conflict, stop and check that the destination is a fresh extraction.
5. Run the new BAT. With the amp off, open Library and check
   a familiar preset, favorites, Settings, the port and Master volume.
   A startup limit may cap Master at 25% without changing its saved value.
   Update shortcuts to point to the new BAT only after verification.

If something is missing, disconnect and stop the new server, then run the
old BAT. To restore from backup, repeat steps 3-5 in another empty folder
using the matching ZIP and the dated backup. Back up any new work first.
A full move of the same version can use a copy of the stopped installation.

## Start Mighty Master

Double-click Start-MightyMaster.bat in a writable folder. The default browser
opens http://127.0.0.1:8769/ once the server starts. Keep the server console open.
The default BAT starts Python in its own window so Ctrl+C stops just the
server. Console logs use local time to the millisecond.
Disconnect the amp and press Ctrl+C in the console to stop. Closing a tab
alone does not stop the server. Use one instance and one editor per amp.
For foreground use without opening a browser, run
`Runtime\python.exe -I -B App\launch.py --no-browser` in the installation
folder. The BAT also accepts --no-browser in the current console, where
cmd.exe may ask to terminate the batch job when you press Ctrl+C.

In Settings, enter a Server port (1024–65535, excluding restricted ports)
and select Save port. Restart the BAT to apply it.
Data/runtime.json is temporary and does not need to be copied.
If the port is busy, first check for an existing editor. Press Enter for a
suggested port, type a different port or press Q to quit. This choice lasts
one launch. Avoid running two instances against the same Data folder.

Favorites start empty on a fresh installation. The editor keeps favorites
from Data/settings.json when you update or move the application. Other
preferences may be imported from the browser on first launch.
Bluetooth requires a compatible Windows adapter.

App contains the editor, static files and device code. Runtime includes
CPython 3.12.16 and local dependencies. No system Python or AI server is needed.
Git excludes Runtime and Data. A source checkout alone lacks the personal
catalog and runtime. Review third-party content before redistribution.

## Auto connect

Settings > Auto connect is off by default. Enable it for one connection
attempt on the next standalone launch. The startup preset stays available
during Bluetooth discovery and if the amp is unavailable. Use Connect to
retry. Direct preset links and embedded cards skip automatic connection.

## Startup amp channel

Settings > Startup amp channel applies only to Auto connect. Channel 1 is
the default, including upgrades from versions without this setting. Select
Channel 1–7 to recall that physical slot or Current channel to keep the
amp selection. Manual Connect always keeps the active channel.

On connection, the editor applies Master and loads the selected amp channel
in place of the startup preset. It does not save to the amp, send the
library preset or enable Live Control. Physical switching can briefly expose
the stored Level. Keep the amp volume low when testing.

## Startup preset

When Auto connect succeeds, the editor loads the preset from **Startup amp
channel**. If the amp is unavailable, the startup preset stays open.

While Auto connect is on, **Startup preset** and the specific preset list
are disabled. To change the fallback, turn off Auto connect, choose a
startup preset and turn Auto connect back on. Your selection is retained.

Settings > Startup preset applies when opening the editor without a ref.
Channel 1 (default) opens the local snapshot of channel 1 or the factory
Default preset 1 when no snapshot exists. Last used remembers the last library preset opened in the
standalone editor. Save as... keeps edits. Unsaved drafts, temporary QR
imports and live amp reads do not replace the remembered library preset.
Specific preset pins a library entry. Missing entries fall back
to Channel 1, then the first available preset.
Direct links take priority. Embedded cards do not change the choice.
Opening a preset does not connect to or write to the amp.

## Import presets from other NUX devices

Use **Import QR** to choose a PNG, JPEG or WebP image. You can also drag
the image into the editor or paste it with Ctrl+V. Use one clear QR code
with a white border. Keep the original image for future use.

- **Mighty Air and Mighty Plug** — compatible QR presets open directly.
  If the QR matches a library entry, the editor opens that entry.
- **Mighty Plug Pro and Mighty Space** — supported QR presets open the
  **Convert to Mighty Air** preview. Conversion is experimental. Live
  device control is available only for Mighty Air V2.

### Import an early Mighty Plug QR

Mighty Master automatically converts supported early QR codes (06 01) to
V2 (06 02). It changes only the version byte. The original image stays
intact. The **Early QR converted to V2** warning shows the amp Level.
Start with Master at 0% and raise it gradually. Sound may differ on hardware.

Choose **Cancel** to keep your current draft or **Open editable preset**
to continue. If the result matches a library preset, that preset opens.
For a new conversion, use **Save as...** to save it under **Converted**.
Importing alone does not save a preset or send it to the amp.

### Review a Plug Pro or Space preset

1. Compare the original signal chain with the Mighty Air preview. Read
   **Changes to review** and check the resulting amp Level.
2. If prompted, choose an Air amp or cabinet for each missing block.
   A **Try** button selects a suggested model. You can choose a different
   model from the list. A replacement amp starts at Level 20.
3. Select **Open converted draft** to review the result in the editor.
   **Cancel** keeps your current draft. Start with Master at 0% and
   raise it gradually when listening.
4. For a new draft, click **Save as...** and enter a name. Choose
   **Save to Converted** if no replacement was required, or **Save to
   Adapted** if you chose an amp or cabinet. Find the result under
   **Converted** or **Adapted** in the library. Saving to the library
   does not write a channel to the amp.

A converted preset can sound different even when no replacement is needed.
Mighty Air uses a fixed effect order and a single EFX slot. Separate EQ,
unsupported effects, bypassed settings and global volume do not carry over.
A custom cabinet impulse response (IR) cannot be recovered from its number.

## Desktop controls

Drag a knob up or down, or scroll. Hold Shift while dragging for fine
adjustments. Preset controls also accept numeric input. Double-click a preset
knob to restore its loaded value. Undo reverses the reset. Double-clicking
Master leaves the volume unchanged.

Settings > Limit Master to 25% on startup is on by default. It caps the
initial value without changing the saved volume. Turn it off to restore the
last saved value on the next launch. Switching this option sends no MIDI.

Click or Tab selection and arrow keys are off by default. Enable them under
Settings > Click knobs to use arrow keys. This setting does not affect reset.

### Sync amp knobs

Settings > Sync amp knobs is on by default and saved in Data/settings.json. When
connected, moving a physical knob updates the linked B draft and its QR,
even with Live Control off. Live Control governs edits sent from the PC.
The app follows movement events and cannot read the starting knob positions.
A saved channel, the A view and unrelated library presets stay unchanged.
Undo groups a continuous turn into one edit. A hardware edit cancels a
pending Save to Amp confirmation.

DRUM follows the physical drum level during playback. The amp sent no
level events while stopped in the firmware 2.3 test. Hardware Start/Stop
also updates the button. Hold DRUM STYLE and turn DRUM for Pattern.
During playback, TAP sets BPM. The editor follows complete tempo messages
including those received on pattern changes. Missing or partial tempo
messages leave the display unchanged. Full scale is capped at the editor
limit of 239 BPM. These events do not edit the preset or Master,
send MIDI back or report the initial state on connection.

Gain follows AMP Gain. TONE follows Treble on Deluxe Rvb, Class A30 and
Stageman, Middle on Starlift, and MidFreq on AGL and MLD. Jazz Clean and
Twin Rvb use Bright. The editor estimates Off for MIDI values 0–63 and On
for 64–127 using the nearest switch position. The hardware threshold is
unverified. The remaining five models follow Presence. Contour is skipped.
See the [TONE measurements for all 13 models](TONE_SWEEP.md).
DLY/RVB follows the Mix control identified by the incoming message without
changing bypass. Volume updates AMP Level directly. It can change playback
independently of the PC Master. A later Master adjustment scales the new Level.

Channel buttons recall physical amp slots. The editor applies the current
Master setting when connecting and switching channels. Physical recall or
saving may briefly expose the stored Level even with Master at zero.
Disconnect requests a drum stop and waits for confirmation when supported.

## Developer checks

Use the development checkout with browser dependencies and test fixtures.
The portable release omits these files. From PowerShell in the project root run

    .\Runtime\python.exe -I -B -m pip check
    Set-Location App
    ..\Runtime\python.exe -E -s -B -m unittest discover

With the editor running and Chrome installed, run each check_*.py file
from App with the same interpreter. These checks use Playwright, temporary
storage for mutations and simulated device traffic. The QR conversion check uses four local
QR codes in Data/BrowserFixtures. The compatibility helpers
webui.py and bundle.py are retained for regression tests only.
