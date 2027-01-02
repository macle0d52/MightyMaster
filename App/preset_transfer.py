"""Mighty Air 2.3 temporary preset transfer and separate confirmed channel write."""
import asyncio
import secrets
import time

from ble_probe import AirError, PANEL_CC, DEFAULT_MASTER, TONE_CC, amp_packet

# QR byte offsets and CC numbers, following Mightier Amp PlugAir processors.
# AMP and IR are always active. Only switchable blocks have an enable CC.
SELECT = (None, 12, 75, 71, 58, 88, 37)
ENABLE = (22, 84, None, None, 56, 28, 36)
PARAMS = ({3:23, 4:24}, {7:21, 8:17, 9:10}, {12:79, 13:81, 14:13, 15:14, 16:15, 17:80},
          {20:11}, {23:51, 24:52, 25:55}, {28:30, 29:31, 30:85}, {33:86, 34:87, 35:34})
RAW = {"Type", "Mode", "Boost", "Bright", "Contour"}
CONFIRM_SECONDS = 60
SAVE = bytes([128,128,176,127,126])


class SaveRejected(AirError):
    """A rejected save before any channel selection or write."""


# Physical TONE routing on Mighty Air 2.3. See the physical TONE knob MIDI mapping in README.md.
TONE_BY_MODEL = {
    "Deluxe Rvb": 15, "Class A30": 15, "Stageman": 15,
    "Starlift": 14,
    "Jazz Clean": 80, "Twin Rvb": 80, "Brit 800": 80, "1987 X 50": 80,
    "Fireman HBE": 80, "Dual Rect": 80, "DIE VH4": 80, "AGL": 80, "MLD": 80,
}


def panel_values(data, slots, events):
    """Apply only the physical controls supported by the current model."""
    values = {}
    for i in (2, 5, 6):
        slot = slots[i]
        model = slot["models"][data[slot["model"]]]
        for param in model["controls"]:
            offset = param["offset"]
            cc = PARAMS[i][offset]
            if cc not in PANEL_CC or cc not in events:
                continue
            if cc in TONE_CC and cc != TONE_BY_MODEL.get(model["name"]):
                continue
            if param["name"] == "Bright":
                # Match the editor's nearest switch position. NUX threshold unknown.
                values[offset] = 127 if events[cc] >= 64 else 0
            elif param["name"] not in RAW:
                values[offset] = round(events[cc] * 100 / 127)
    return values


def groups(data, slots, master=DEFAULT_MASTER):
    if len(data) != 42 or data[1] != 2:
        raise AirError("Only verified V2 presets can be sent.")
    # Lower AMP Level before any tone change, and again immediately after
    # selecting the model. Only raise it once the entire chain is configured.
    result = [[(81, 0)]]
    for i, slot in enumerate(slots):
        index = data[slot["model"]] if slot["model"] is not None else 0
        controls = slot["models"][index]["controls"]
        commands = []
        if SELECT[i] is not None:
            commands.append((SELECT[i], index))
            if i == 2:
                commands.append((81, 0))
        for p in controls:
            offset = p["offset"]
            if offset == 13:
                continue
            value = data[offset]
            code = value if p["name"] in RAW else value * 127 // 100
            commands.append((PARAMS[i][offset], code))
        if ENABLE[i] is not None:
            commands.append((ENABLE[i], 127 if data[slot["switch"]] else 0))
        if any(cc >= 127 or not 0 <= value <= 127 for cc, value in commands):
            raise AirError("Invalid preset command.")
        result.append(commands)
    result.append([(81, amp_packet("Level", data[13], master)[-1])])
    return result


def live_groups(before, after, slots, master, first=False):
    """Diff the mapped MIDI parameters, keeping model-specific writes together."""
    old = groups(before, slots, master)
    new = groups(after, slots, master)
    changes = []
    labels = []
    mute = False
    for i, slot in enumerate(slots):
        previous, desired = old[i+1], new[i+1]
        selector, switch = SELECT[i], ENABLE[i]
        if selector is not None and previous[0] != desired[0]:
            # Send every parameter after a model change, even if bytes coincide.
            mute |= switch is None
            commands = ([(switch, 0)] if switch is not None and previous[-1][1] else []) + desired
        else:
            commands = [pair for pair in desired if pair not in previous]
            if switch is not None and (switch, 0) in commands:
                commands.remove((switch, 0))
                commands.insert(0, (switch, 0))
        if commands:
            changes.append(commands)
            labels.append(slot["slot"])
    if mute:
        changes = [new[0], *changes, new[-1]]
    elif old[-1] != new[-1] or (first and (changes or before[13]!=after[13])):
        if first or after[13] < before[13]:
            changes.insert(0, new[-1])
        else:
            changes.append(new[-1])
    if old[-1] != new[-1] and "AMP" not in labels:
        labels.append("AMP")
    return changes, labels


def matches(target, actual, slots):
    # Percent controls can round by one step on the 7-bit MIDI round trip.
    for slot in slots:
        switch, model = slot["switch"], slot["model"]
        if switch is not None and bool(target[switch]) != bool(actual[switch]):
            return False
        if model is not None and target[model] != actual[model]:
            return False
        for p in slot["models"][target[model] if model else 0]["controls"]:
            k = p["offset"]
            if abs(target[k]-actual[k]) > (0 if p["name"] in RAW else 1):
                return False
    return True


class Transfer:
    def __init__(self, air, slots):
        self.air = air
        self.slots = slots
        self.baseline = air.snapshot
        self.target = None
        self.ticket = None

    async def guard(self):
        if self.air.snapshot != self.baseline or await self.air.selected() != self.baseline[0]:
            raise AirError("Channel changed. Read the amp again.")

    async def check_saved(self):
        if await self.air.read() != self.baseline:
            raise AirError("Saved channel changed. Reconnect before continuing.")

    async def execute(self, plan):
        checks = writes = 0.0
        try:
            for group in plan:
                start = time.perf_counter()
                await self.guard()
                checked = time.perf_counter()
                checks += checked-start
                for cc, value in group:
                    packet = bytes([128,128,176,cc,value])
                    await asyncio.wait_for(self.air.write_midi(packet, response=True), 3)
                writes += time.perf_counter()-checked
        except AirError:
            raise
        except Exception as exc:
            raise AirError("Transfer interrupted. Sound may be partially changed. Reconnect and Restore.") from exc
        return dict(checkMs=round(checks*1000,1), writeMs=round(writes*1000,1))

    async def edit(self, before, data):
        self.ticket = None
        plan, labels = live_groups(before, data, self.slots, self.air.master,
                                   first=self.air.source_level is None)
        timing = await self.execute(plan)
        # Different source levels may share a MIDI code, particularly at Master 0.
        # Keep the new value for the next master move even without a CC81 write.
        if before[13] != data[13] or any(cc == 81 for group in plan for cc, _ in group):
            self.air.source_level = data[13]
        if self.target is not None:
            self.target = data
        return dict(blocks=labels, **timing)

    async def apply(self, data):
        self.ticket = None
        self.target = None
        plan = groups(data, self.slots, self.air.master)
        await self.check_saved()
        await self.execute(plan)
        await self.guard()
        self.target = data
        self.air.source_level = data[13]

    def storage_target(self):
        return self.target

    def prepare(self, data, destination=None):
        if self.target is None or self.target != data:
            raise AirError("Send this version to the amp before saving.")
        token = secrets.token_urlsafe(24)
        self.ticket = (token, time.monotonic()+CONFIRM_SECONDS, data, self.air.master, destination or self.baseline)
        return token

    async def commit(self, token, backup):
        ticket, self.ticket = self.ticket, None
        if (not ticket or not isinstance(token, str) or not secrets.compare_digest(ticket[0], token)
                or time.monotonic() > ticket[1] or self.target != ticket[2] or self.air.master != ticket[3]):
            raise SaveRejected("Confirmation expired or invalid. Nothing was saved. Open Save to Amp again.")
        await self.check_saved()
        destination = ticket[4]
        if destination != self.baseline:
            channel, expected = destination
            if await self.air.read_channel(channel) != expected:
                raise SaveRejected("Destination changed. Nothing was saved. Review it in Save to Amp again.")
            await self.guard()
            await self.air.select_channel(channel)
            if await self.air.read() != destination:
                raise AirError("Destination mismatch. Nothing was saved.")
            self.baseline = destination
        # The stored channel cannot reveal manual knob changes. Reapply the confirmed draft.
        saved_copy = backup()
        await self.apply(ticket[2])
        await self.guard()
        level = self.target[13]
        original = amp_packet("Level", level, 100)
        playback = amp_packet("Level", level, self.air.master)
        write = self.air.write_midi
        restoring = False
        try:
            try:
                # Mighty Air saves the active CC81. Follow Mightier Amp's 200 ms
                # settling interval without changing the session Master.
                if original != playback:
                    await asyncio.wait_for(write(original, response=True), 3)
                    await asyncio.sleep(0.2)
                    await self.guard()
                await asyncio.wait_for(write(SAVE, response=True), 3)
                await asyncio.sleep(0.7)
            finally:
                if original != playback:
                    restoring = True
                    await self.guard()
                    await asyncio.wait_for(write(playback, response=True), 3)
                    restoring = False
            channel, raw = await self.air.read()
            if channel != self.baseline[0] or not matches(self.storage_target(), bytes([11,2])+raw[:40], self.slots):
                raise ValueError("Readback differs")
            self.air.source_level = level
        except Exception as exc:
            if restoring:
                raise AirError("Save unverified. Master restore failed. Keep the guitar muted and check the amp.") from exc
            raise AirError("Save unverified. Check the channel before retrying. Backup in My presets.") from exc
        return saved_copy
