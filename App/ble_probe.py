"""Mighty Air BLE MIDI transport. The command-line probe only reads."""
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter

NAME = "NUX MIGHTY AIR MIDI"
MIDI = "7772e5db-3868-4112-a1a9-f2669d106bf3"
AMP_CC = {"Gain": 79, "Contour": 79, "Level": 81, "Bass": 13, "Middle": 14,
          "Treble": 15, "Presence": 80, "Bright": 80, "Cut": 80, "MidFreq": 80}
SWITCHES = {"Bright": (0, 127), "Contour": (0, 64, 127)}
DEFAULT_MASTER = 25
TONE_CC = {14, 15, 80}
PANEL_CC = {79, 81, 85, 87} | TONE_CC
DRUM_PLAY_CC = 122
DRUM_STYLE_CC = 123
DRUM_LEVEL_CC = 125
DRUM_CC = {DRUM_PLAY_CC, DRUM_STYLE_CC, DRUM_LEVEL_CC}
FEEDBACK_CC = PANEL_CC | DRUM_CC
TEMPO_CC = {99, 98, 6, 38}
ECHO_SECONDS = 0.35


def check_master(value):
    if type(value) is not int or not 0 <= value <= 100:
        raise AirError("Master volume must be an integer from 0 to 100.")
    return value


def amp_packet(name, value, master=DEFAULT_MASTER):
    if not isinstance(name, str) or name not in AMP_CC or type(value) is not int:
        raise AirError("Invalid amp parameter.")
    if name in SWITCHES:
        if value not in SWITCHES[name]:
            raise AirError("Unsupported switch position.")
        code = value
    elif 0 <= value <= 100:
        code = (value * check_master(master) * 127 // 10000 if name == "Level"
                else value * 127 // 100)
    else:
        raise AirError("Amp value out of range.")
    return bytes([128, 128, 176, AMP_CC[name], code])


# Mighty Air CC mapping and 14-bit tempo from tuntorius/mightier_amp,
# lib/bluetooth/devices/communication/plugAirCommunication.dart.
def drum_packets(settings):
    if settings == "stop":
        controls = [(DRUM_PLAY_CC, 0)]
    else:
        limits = {"style": (0, 10), "bpm": (40, 239), "level": (0, 100)}
        if not isinstance(settings, dict) or settings.get("action") not in ("start", "apply", "edit"):
            raise AirError("Invalid drum action.")
        fields = settings.keys() - {"action"}
        if not fields or not fields <= limits.keys() or (settings["action"] != "edit" and fields != limits.keys()):
            raise AirError("Invalid drum settings.")
        for key in fields:
            low, high = limits[key]
            if type(settings[key]) is not int or not low <= settings[key] <= high:
                raise AirError("Invalid drum value.")
        controls = []
        if "level" in fields:
            controls.append((DRUM_LEVEL_CC, settings["level"] * 127 // 100))
        if "style" in fields:
            controls.append((DRUM_STYLE_CC, settings["style"]))
        if "bpm" in fields:
            tempo = (settings["bpm"] - 40) * 16384 // 200
            controls.extend([(98, 6), (99, 38), (6, tempo >> 7), (38, tempo & 127)])
        if settings["action"] == "start":
            controls.append((DRUM_PLAY_CC, 127))
    return [bytes((128, 128, 176, cc, value)) for cc, value in controls]


class AirError(Exception):
    pass


def assemble(frames, channel):
    parts = {}
    for f in frames:
        if (len(f) == 20 and f[2:5] == bytes([240, 7, channel])
                and f[18] >= 128 and f[-1] == 247 and f[5] in range(64, 68)):
            parts[f[5]] = f[6:18]
    if len(parts) != 4:
        raise ValueError("Incomplete preset")
    return b"".join(parts[i] for i in range(64, 68))


class Air:
    def __init__(self, client):
        self.client = client
        self.firmware_version = None
        self.battery_received = asyncio.Event()
        self.battery = None
        self.battery_due = 0
        self.unplug_refresh = None
        self.battery_retry = None
        self.battery_deadline = None
        self.master = DEFAULT_MASTER
        self.source_level = None
        self.queue = asyncio.Queue(maxsize=64)
        self.snapshot = None
        self.channel_notice = asyncio.Event()
        self.activity = asyncio.Event()
        self.sync_knobs = False
        self.knobs = {}
        self.drum_panel = {}
        self.tempo_parts = []
        self.tempo_started = 0.0
        self.recent_writes = {}

    async def write_midi(self, packet, *, response):
        if len(packet) == 5 and packet[2] == 176 and packet[3] in FEEDBACK_CC:
            # Filter only a short, exact loopback, including scaled CC81 and mutes.
            self.recent_writes[packet[3:]] = perf_counter()
        await self.client.write_gatt_char(MIDI, packet, response=response)

    def receive_tempo(self, cc, value):
        # Air 2.3 sends selectors in the opposite order from the PC command.
        now = perf_counter()
        if cc == 99:
            self.tempo_parts = [6] if value == 6 else []
            self.tempo_started = now
        elif now - self.tempo_started > 0.5:
            self.tempo_parts.clear()
        elif cc == 98 and value == 38 and self.tempo_parts == [6]:
            self.tempo_parts.append(value)
        elif cc == 6 and len(self.tempo_parts) == 2:
            self.tempo_parts.append(value)
        elif cc == 38 and len(self.tempo_parts) == 3:
            raw = (self.tempo_parts[2] << 7) | value
            self.tempo_parts.clear()
            self.drum_panel["bpm"] = min(239, 40 + round(raw * 200 / 16384))
            self.activity.set()
        else:
            self.tempo_parts.clear()

    def pc_usb_changed(self, present):
        # Allow the reported charge to settle after removing PC power.
        self.unplug_refresh = None if present else perf_counter() + 5

    async def poll_battery(self):
        # Keep optional telemetry out of the preset request queue.
        now = perf_counter()
        if self.battery_deadline is not None and now >= self.battery_deadline:
            self.battery_deadline = self.battery = None
        if self.unplug_refresh is not None:
            if now < self.unplug_refresh:
                return
            self.unplug_refresh = None
        elif now < self.battery_due:
            if self.battery_retry is None or now < self.battery_retry:
                return
        # Retry only a missed first reading, once per connection.
        self.battery_retry = now + 1 if self.battery_due == 0 else None
        self.battery_received.clear()
        self.battery_due = now + 15
        self.battery_deadline = now + 3
        packet = bytes.fromhex("80 80 f0 00 11 22 30 00 70 05 42 00 00 00 00 80 f7")
        try:
            await asyncio.wait_for(self.write_midi(packet, response=False), 0.5)
        except Exception:
            # An unavailable battery reading must not disconnect Live Control.
            self.battery_deadline = self.battery = None
            return
        # Give the amp time to reply before the next channel preview request.
        # Late notifications still update the indicator outside this short wait.
        if not self.battery_received.is_set():
            try:
                await asyncio.wait_for(self.battery_received.wait(), 0.25)
            except TimeoutError:
                pass

    def receive(self, _, data):
        # Mighty Air 2.3, Mightier Amp plugAirCommunication / NuxDevice.
        if data[2:11] == bytes.fromhex("f0 00 11 22 30 00 70 05 42"):
            if (self.battery_deadline is not None and len(data) == 17
                    and data[0] >= 128 and data[1] >= 128 and data[-2] >= 128
                    and data[-1] == 247 and data[11] <= 100 and max(data[12:15]) < 128):
                self.battery_retry = None
                self.battery = data[11]
                self.battery_received.set()
                self.battery_deadline = None
                self.activity.set()
            return
        valid_cc = (len(data) == 5 and data[0] & 0x80 and data[1] & 0x80
                    and data[2] == 176 and data[4] < 128)
        if valid_cc and data[3] in TEMPO_CC:
            if self.sync_knobs:
                self.receive_tempo(data[3], data[4])
            return
        self.tempo_parts.clear()
        # A notification is a hint only. Never use its channel byte as a Level source.
        if (len(data) in (4, 5) and data[0] & 0x80 and data[1] & 0x80 and
                ((len(data) == 5 and data[2:4] == b"\xb0\x31") or
                 (len(data) == 4 and data[2] == 0xc0)) and data[-1] < 7):
            self.knobs.clear()
            self.channel_notice.set()
            self.activity.set()
            return
        if valid_cc and data[3] in FEEDBACK_CC:
            if data[3] in DRUM_CC:
                # Global controls are independent of the channel and QR draft.
                if self.sync_knobs:
                    sent = self.recent_writes.pop(bytes(data[3:]), None)
                    if sent is None or perf_counter() - sent > ECHO_SECONDS:
                        if data[3] == DRUM_LEVEL_CC:
                            self.drum_panel["level"] = round(data[4] * 100 / 127)
                        elif data[3] == DRUM_STYLE_CC:
                            if data[4] <= 10:
                                self.drum_panel["style"] = data[4]
                        elif data[4] in (0, 127):
                            self.drum_panel["playing"] = data[4] == 127
                        if self.drum_panel:
                            self.activity.set()
                return
            if self.sync_knobs and not self.channel_notice.is_set():
                sent = self.recent_writes.pop(bytes(data[3:]), None)
                if sent is None or perf_counter() - sent > ECHO_SECONDS:
                    # Bound the backlog to one value per knob during BLE requests.
                    self.knobs[data[3]] = data[4]
                    self.activity.set()
            return
        if not self.queue.full():
            self.queue.put_nowait(bytes(data))

    async def request(self, payload, parse):
        while not self.queue.empty():
            self.queue.get_nowait()
        packet = bytes.fromhex("80 80 f0 00 11 22 30 00") + payload + b"\x80\xf7"
        frames = []
        async with asyncio.timeout(3):
            await self.client.write_gatt_char(MIDI, packet, response=False)
            while True:
                f = await self.queue.get()
                if len(f) < 5 or f[2] != 240 or f[-1] != 247:
                    continue
                frames.append(f)
                result = parse(frames)
                if result is not None:
                    return result

    async def selected(self):
        def parse(frames):
            f = frames[-1]
            if len(f) >= 16 and f[3] == 23 and f[6] < 7:
                return f[6]
        return await self.request(bytes([112, 22, 0]), parse)

    async def read(self):
        previous = self.snapshot
        self.snapshot = None

        def firmware(frames):
            f = frames[-1]
            if len(f) == 12 and f[2:9] == bytes.fromhex("f0 00 11 22 30 00 10"):
                return f[9]

        self.firmware_version = None
        version = await self.request(bytes([0]), firmware)
        if version != 23:
            raise AirError("This preview supports Mighty Air firmware 2.3 only.")
        channel = await self.selected()

        a = await self.read_channel(channel)
        if await self.selected() != channel:
            raise AirError("Channel changed. Read again.")
        self.firmware_version = f"{version // 10}.{version % 10}"
        self.snapshot = channel, a
        if previous != self.snapshot:
            self.source_level = None
        return self.snapshot

    async def read_channel(self, channel):
        if type(channel) is not int or not 0 <= channel < 7:
            raise AirError("Invalid channel.")

        def preset(frames):
            try:
                return assemble(frames, channel)
            except ValueError:
                return None

        a, b = [await self.request(bytes([112, 6, channel]), preset) for _ in range(2)]
        if a != b:
            raise AirError("Saved preset changed. Read again.")
        return a

    async def silence_level(self):
        self.source_level = None
        await asyncio.wait_for(self.write_midi(
            amp_packet("Level", 0), response=True), 3)

    async def select_channel(self, channel, *, playback=None):
        """Recall a verified slot. A save destination stays muted until transfer."""
        if type(channel) is not int or not 0 <= channel < 7:
            raise AirError("Invalid channel.")
        if playback is not None and (not isinstance(playback, bytes) or len(playback) != 48):
            raise AirError("Invalid channel snapshot.")
        select = bytes([128, 128, 176, 49, channel])
        level = amp_packet("Level", playback[11] if playback is not None else 0, self.master)
        write = self.write_midi
        if playback is None:
            await self.silence_level()
        self.source_level = None
        try:
            # Like Mightier Amp on Plug/Air, submit two separate writes in order.
            # No GATT response, probe, scheduler delay or UI round trip between CCs.
            async with asyncio.timeout(3):
                await write(select, response=False)
                await write(level, response=False)
            for attempt in range(5):
                if await self.selected() == channel:
                    break
                if attempt == 4:
                    raise AirError("Channel switch not confirmed. Read the amp again.")
                await asyncio.sleep(0.05)
            # An unacknowledged pair cannot guarantee delivery. Reassert Level
            # once selection is confirmed, even on amps that send no notification.
            await asyncio.wait_for(write(level, response=True), 3)
            if playback is not None:
                actual = await self.read_channel(channel)
                if actual != playback or await self.selected() != channel:
                    raise AirError("Channel or preset changed during recall. Reconnect.")
                self.snapshot = channel, actual
                self.source_level = actual[11]
        except (Exception, asyncio.CancelledError):
            # A failed write can still have reached the amp. Never retry CC49.
            self.snapshot = None
            await self.silence_level()
            raise

    async def set_master(self, value, *, zero_now=False):
        if zero_now and value != 0:
            raise AirError("Expected zero volume.")
        self.master = check_master(value)
        if self.snapshot is None:
            raise AirError("Read a channel first.")
        # A temporary preset takes precedence over the stored channel, even at Level 0.
        level = self.source_level if self.source_level is not None else self.snapshot[1][11]
        await self.adjust("Level", level)

    async def drums(self, settings):
        for packet in drum_packets(settings):
            await asyncio.wait_for(self.write_midi(packet, response=True), 3)

    async def adjust(self, name, value):
        packet = amp_packet(name, value, self.master)
        if not self.snapshot:
            raise AirError("Read a channel first.")
        channel, _ = self.snapshot
        start = perf_counter()
        if await self.selected() != channel:
            self.snapshot = None
            raise AirError("Channel changed. Reconnect before adjusting controls.")
        checked = perf_counter()
        if name != "Level" and self.source_level is None:
            level = self.snapshot[1][11]
            first = amp_packet("Level", level, self.master)
            await asyncio.wait_for(self.write_midi(first, response=True), 3)
            self.source_level = level
        await asyncio.wait_for(self.write_midi(packet, response=True), 3)
        if name == "Level":
            self.source_level = value
        return dict(checkMs=round((checked-start)*1000, 1),
                    writeMs=round((perf_counter()-checked)*1000, 1))


@asynccontextmanager
async def connect():
    try:
        from bleak import BleakClient, BleakScanner
    except ImportError:
        raise AirError("Bluetooth support is missing. Install the optional Bleak dependencies.")
    device = await BleakScanner.find_device_by_name(NAME, timeout=8)
    if device is None:
        raise AirError("Mighty Air not found. Disconnect the phone app and check Bluetooth.")
    async with BleakClient(device, timeout=10) as client:
        air = Air(client)
        await client.start_notify(MIDI, air.receive)
        await asyncio.sleep(0.6)
        yield air


async def main():
    async with connect() as air:
        channel, data = await air.read()
        print("Channel index", channel, "Matching reads", data.hex(" "))


if __name__ == "__main__":
    asyncio.run(main())
