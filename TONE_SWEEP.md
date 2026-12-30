# Mighty Air 2.3 physical TONE sweep

Measured on 2026-12-29. Each row gives the incoming MIDI controller number
and the AMP parameter assigned to it by the model's control map. The
measurements establish the messages sent by the knob. They do not establish
the audible DSP response or the official app's switch threshold.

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

## Reproducing the measurement

1. Subscribe to BLE MIDI notifications on a Mighty Air running firmware 2.3.
   Capture all incoming control changes before the editor's panel filter.
2. Verify the selected model. For this run the first six rows used saved
   channels 1 through 6, with CC49 marking each channel change. The remaining
   rows used temporary CC75 model selections on channel 6 with Level set to
   zero before and after each selection. Those labels follow the commands
   sent. Independent live model readback was unavailable.
3. Turn only TONE fully left, fully right and back to center. Group incoming
   CC messages by model and count the raw values before rounding. Event
   counts and observed endpoints can vary with motion and sampling.
4. Recall the original channel and compare saved patches. This run recalled
   channel 1 at 25% of its stored Level. All seven saved patches matched
   their initial bytes.

## Editor implications

At revision 10ab7cb the panel filter accepts CC80 and skips switches.
It misses CC15 on Deluxe Rvb, Stageman and Class A30 (which also has Cut). It also misses CC14 on Starlift, which has a separate MidFreq
control. Jazz Clean and Twin Rvb send intermediate CC80 values across the
full range. Verify the Bright transition in MightyAmp before choosing a
conversion to Off or On.

## MightyAmp comparison on 2026-12-30

Ilia observed Bright change from Off to On around the midpoint of physical
TONE on Twin Rvb in MightyAmp. This is consistent with the editor estimate.
The earlier CC80 capture crossed from 63 to 66 and back to 63 without a
simultaneous app reading. Exact raw boundary and hysteresis remain unknown.

On Jazz Clean, Ilia observed the Bright transition near 12 o'clock in both
directions. The earlier Jazz Clean sweep included 64 to 63 and 63 to 66.
Neither observation establishes an exact CC80 threshold or DSP response.
Keep 0–63 Off and 64–127 On as an estimate for both models.
