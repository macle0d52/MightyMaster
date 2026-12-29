# Mighty Master

Personal browser edition for NUX Mighty Air V2 on Windows x64.

Double-click Start-MightyMaster.bat in a writable folder. The default browser
opens http://127.0.0.1:8769/ once the server starts. Keep the console open.
Disconnect the amp and press Ctrl+C in the console to stop. Closing a tab
alone does not stop the server. Use one instance and one editor per amp.
Use Start-MightyMaster.bat --no-browser for manual browser startup.

Copy the entire folder while stopped to move this installation. Keep Data
backed up separately. Data/Presets includes personal files, channel snapshots,
Converted, Adapted and Trash. Data/Sources contains historical provenance.
The original source image caches are not required. Browser favorites, Live QR, Master volume, Live Control timing and knob
keyboard preferences stay in the browser profile for this origin. They are
not part of the folder. Bluetooth requires a compatible Windows adapter.

App contains the editor, static files, device code and tests. Runtime includes
CPython 3.12.16 and local dependencies. No system Python or AI server is needed.
Git excludes Runtime and Data. A source checkout alone lacks the personal
catalog and runtime. Review third-party content before redistribution.

## Desktop controls

Drag a knob up or down, or scroll. Hold Shift while dragging for fine
adjustments. Preset controls also accept numeric input. Double-click a preset
knob to restore its loaded value. Undo reverses the reset. Double-clicking
Master leaves the volume unchanged.

Click or Tab selection and arrow keys are off by default. Enable them under
Settings > Click knobs to use arrow keys. This setting does not affect reset.

### Sync amp knobs

Settings > Sync amp knobs is on by default and saved in the browser. When
connected, moving a physical knob updates the linked B draft and its QR,
even with Live Control off. Live Control governs edits sent from the PC.
The app follows movement events and cannot read the starting knob positions.
A saved channel, the A view and unrelated library presets stay unchanged.
Undo groups a continuous turn into one edit. A hardware edit cancels a
pending Save to Amp confirmation.

Gain follows AMP Gain. TONE follows Treble on Deluxe Rvb, Class A30 and
Stageman, Middle on Starlift, and MidFreq on AGL and MLD. Jazz Clean and
Twin Rvb use Bright. The editor estimates Off for MIDI values 0–63 and On
for 64–127 using the nearest switch position. The hardware threshold is
unverified. The remaining five models follow Presence. Contour is skipped.
See the [TONE measurements for all 13 models](TONE_SWEEP.md).
DLY/RVB follows the Mix control identified by the incoming message without
changing bypass. Volume updates AMP Level directly. It can change playback
independently of the PC Master. A later Master adjustment scales the new Level.

Channel buttons recall physical amp slots. The editor applies the browser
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
