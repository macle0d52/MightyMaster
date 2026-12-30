# Mighty Master

Personal browser edition for NUX Mighty Air V2 on Windows x64.

Double-click Start-MightyMaster.bat in a writable folder. The default browser
opens http://127.0.0.1:8769/ once the server starts. Keep the console open.
Disconnect the amp and press Ctrl+C in the console to stop. Closing a tab
alone does not stop the server. Use one instance and one editor per amp.
Use Start-MightyMaster.bat --no-browser for manual browser startup.

In Settings, enter a Server port (1024–65535, excluding restricted ports)
and select Save port. Restart the BAT to apply it. Updated LocalAI cards read the active port from Data/runtime.json
and verify its instance ID at /health. When stopped, the saved port applies.
The runtime file is temporary and does not need to be copied.
If the port is busy, first check for an existing editor. Press Enter for a
suggested port, type a different port or press Q to quit. This choice lasts
one launch. Avoid running two instances against the same Data folder.

Copy the entire folder while stopped to move this installation. Keep Data
backed up separately. Data/Presets includes personal files, channel snapshots,
Converted, Adapted and Trash. Data/Sources contains historical provenance.
The original source image caches are not required. Data/settings.json stores
favorite slugs, Live QR, Master volume, its startup limit and the three
other Settings switches. On first launch without this file the standalone
editor copies existing preferences from the current browser at the active port.
The file takes precedence on later launches, including in other profiles.
Keep it with Data when moving the app. Bluetooth requires a compatible Windows adapter.

App contains the editor, static files, device code and tests. Runtime includes
CPython 3.12.16 and local dependencies. No system Python or AI server is needed.
Git excludes Runtime and Data. A source checkout alone lacks the personal
catalog and runtime. Review third-party content before redistribution.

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

From PowerShell in the project root run

    .\Runtime\python.exe -I -B -m pip check
    Set-Location App
    ..\Runtime\python.exe -E -s -B -m unittest discover

With the editor running and Chrome installed, run each check_*.py file
from App with the same interpreter. These checks use Playwright, temporary
storage for mutations and simulated device traffic. The QR conversion check uses four local
images in Data/BrowserFixtures. The compatibility helpers
webui.py and bundle.py are retained for regression tests only.
