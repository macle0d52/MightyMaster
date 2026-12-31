"""Live Control tests without BLE hardware."""
from contextlib import asynccontextmanager
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import ble_probe
import editor
from air import unpack
from test_native_qr import NATIVE, early_fixture


class FakeMidi:
    is_connected = True

    def __init__(self):
        self.channel = 4
        self.version = 23
        self.percent = 19
        self.patch = unpack(NATIVE)[2:] + bytes(8)
        self.writes = []
        self.trace = []
        self.channels = {}
        self.air = ble_probe.Air(self)

    async def write_gatt_char(self, uuid, packet, response):
        def reply(data):
            self.air.receive(None, bytes([128, 128, 240]) + data + bytes([128, 247]))

        self.trace.append((packet, response))
        if packet[2] == 176:
            self.writes.append(packet)
            if packet[3] == 49:
                self.channel = packet[4]
        elif packet == bytes.fromhex("80 80 f0 00 11 22 30 00 70 05 42 00 00 00 00 80 f7"):
            reply(bytes.fromhex("00 11 22 30 00 70 05 42") + bytes([self.percent, 5, 78, 58]))
        elif packet[8:-2] == bytes([0]):
            reply(bytes.fromhex("00 11 22 30 00 10") + bytes([self.version]))
        elif packet[8:-2] == bytes([112, 22, 0]):
            reply(bytes([23, 0, 0, self.channel]) + bytes(10))
        elif packet[8:10] == bytes([112, 6]):
            index = packet[10]
            data = self.channels.get(index, self.patch)
            for i in (2, 0, 3, 1):
                reply(bytes([7, index, 64+i]) + data[i*12:i*12+12])
        else:
            raise AssertionError("Unexpected BLE packet")

    @asynccontextmanager
    async def connect(self):
        yield self.air


class BatteryTest(unittest.IsolatedAsyncioTestCase):
    async def test_startup_retry_only_on_missing_reply(self):
        from unittest.mock import AsyncMock
        for answered in (False, True):
            air = ble_probe.Air(AsyncMock())
            with patch.object(ble_probe, "perf_counter", return_value=10) as clock:
                await air.poll_battery()
                if answered:
                    air.receive(None, bytes.fromhex("80 80 f0 00 11 22 30 00 70 05 42 00 05 4e 3a 80 f7"))
                for now in (10.5, 11, 12, 14, 24.99):
                    clock.return_value = now
                    await air.poll_battery()
                    expected = 1 if answered or now < 11 else 2
                    self.assertEqual(air.client.write_gatt_char.await_count, expected)
                clock.return_value = 25 if answered else 26
                await air.poll_battery()
                self.assertEqual(air.client.write_gatt_char.await_count, expected + 1)

    async def test_pc_usb_settle_and_reconnect(self):
        device = FakeMidi()
        air = device.air
        with patch.object(ble_probe, "perf_counter", return_value=10) as clock:
            await air.poll_battery()
            clock.return_value = 11
            air.pc_usb_changed(False)
            clock.return_value = 12
            air.pc_usb_changed(True)
            clock.return_value = 16
            await air.poll_battery()
            self.assertEqual(len(device.trace), 1)
            clock.return_value = 24
            air.pc_usb_changed(False)
            clock.return_value = 28.999
            await air.poll_battery()
            self.assertEqual(len(device.trace), 1)
            clock.return_value = 29
            await air.poll_battery()
            self.assertEqual(len(device.trace), 2)
            self.assertEqual(air.battery_due, 44)

    async def test_timeout_and_retry(self):
        from unittest.mock import AsyncMock
        air = ble_probe.Air(AsyncMock())
        air.battery = 19
        air.battery_due = 10  # A subsequent regular poll.
        with patch.object(ble_probe, "perf_counter", return_value=10) as clock:
            await air.poll_battery()
            air.receive(None, bytes.fromhex("80 80 f0 00 11 22 30 00 70 05 42 65 05 4e 3a 80 f7"))
            clock.return_value = 13
            await air.poll_battery()
            self.assertIsNone(air.battery)
            self.assertEqual(air.client.write_gatt_char.await_count, 1)
            clock.return_value = 24.999
            await air.poll_battery()
            self.assertEqual(air.client.write_gatt_char.await_count, 1)
            clock.return_value = 25
            await air.poll_battery()
            self.assertEqual(air.client.write_gatt_char.await_count, 2)
            air.receive(None, bytes.fromhex("80 80 f0 00 11 22 30 00 70 05 42 00 05 4e 3a 80 f7"))
            self.assertEqual(air.battery, 0)
            self.assertTrue(air.queue.empty())


class LiveTest(unittest.TestCase):
    def setUp(self):
        self.device = FakeMidi()
        self.enterContext(patch.object(ble_probe, "connect", self.device.connect))
        self.client = self.enterContext(TestClient(editor.app, base_url=editor.ORIGIN))

    def open(self, origin=editor.ORIGIN):
        return self.client.websocket_connect(f"{editor.ORIGIN.replace('http:', 'ws:')}/live", headers={"origin": origin})

    def test_usb_removal_refreshes_battery(self):
        url = editor.ORIGIN.replace("http:", "ws:") + "/live?battery=1&usb=1"
        from time import monotonic
        from itertools import chain, repeat
        with patch.object(editor, "amp_usb_present", side_effect=chain([True], repeat(False))):
            with self.client.websocket_connect(url, headers={"origin": editor.ORIGIN}) as ws:
                self.assertEqual(ws.receive_json()["firmwareVersion"], "2.3")
                self.assertEqual(ws.receive_json(), {"batteryPercent": 19})
                self.assertEqual(ws.receive_json(), {"ampUsb": True})
                self.device.percent = 14
                self.assertEqual(ws.receive_json(), {"ampUsb": False})
                removed = monotonic()
                self.assertEqual(ws.receive_json(), {"batteryPercent": 14})
                self.assertGreaterEqual(monotonic() - removed, 4.9)
                self.assertEqual(sum(p[8:11] == bytes.fromhex("70 05 42")
                                     for p, _ in self.device.trace), 2)
                self.assertFalse(self.device.writes)

    def test_battery_feedback(self):
        url = editor.ORIGIN.replace("http:", "ws:") + "/live?battery=1"
        with self.client.websocket_connect(url, headers={"origin": editor.ORIGIN}) as ws:
            self.assertEqual(ws.receive_json()["firmwareVersion"], "2.3")
            self.assertEqual(ws.receive_json(), {"batteryPercent": 19})
            commands = [packet[8:-2] for packet, _ in self.device.trace]
            battery = bytes.fromhex("70 05 42 00 00 00 00")
            self.assertEqual(commands[0], bytes([0]))
            self.assertEqual(commands[-1], battery)
            self.assertEqual(commands.count(battery), 1)
            self.assertFalse(self.device.writes)

    def test_failed_verification_never_polls_battery(self):
        url = editor.ORIGIN.replace("http:", "ws:") + "/live?battery=1"
        with patch.object(self.device.air, "read", side_effect=TimeoutError), self.assertLogs("mighty_master") as logs:
            with self.client.websocket_connect(url, headers={"origin": editor.ORIGIN}) as ws:
                self.assertEqual("Could not verify the amp or preset. Reconnect and try again.", ws.receive_json()["error"])
        self.assertIn("firmware and preset verification (TimeoutError)", logs.output[0])
        self.assertFalse(self.device.trace)

    def test_panel_frames_and_switch_models(self):
        from preset_transfer import panel_values
        air = self.device.air
        air.sync_knobs = True
        for v in range(128):
            air.receive(None, bytearray([128, 128, 176, 79, v]))
        air.receive(None, bytes.fromhex("80 80 b0 50 6a"))
        air.receive(None, bytes.fromhex("80 80 b0 51 22"))
        air.receive(None, bytes.fromhex("80 80 b0 55 00"))
        air.receive(None, bytes.fromhex("80 80 b0 57 55"))
        self.assertTrue(air.queue.empty())
        raw = bytearray(unpack(NATIVE))
        self.assertEqual(panel_values(raw, editor.SLOTS, air.knobs),
                         {12:100, 13:27, 17:83, 30:0, 34:67})
        raw[11] = 2
        self.assertEqual(panel_values(raw, editor.SLOTS, air.knobs)[17], 127)
        raw[11] = 10
        self.assertNotIn(12, panel_values(raw, editor.SLOTS, air.knobs))
        air.receive(None, bytes.fromhex("80 80 b0 31 01"))
        air.receive(None, bytes.fromhex("80 80 b0 4f 10"))
        self.assertFalse(air.knobs)

    def test_physical_tone_routing(self):
        from preset_transfer import panel_values
        models = {
            "Jazz Clean": (80, "Bright"), "Twin Rvb": (80, "Bright"),
            "Deluxe Rvb": (15, "Treble"), "Stageman": (15, "Treble"),
            "Class A30": (15, "Treble"), "Starlift": (14, "Middle"),
            "AGL": (80, "MidFreq"), "MLD": (80, "MidFreq"),
            "Brit 800": (80, "Presence"), "1987 X 50": (80, "Presence"),
            "Fireman HBE": (80, "Presence"), "Dual Rect": (80, "Presence"),
            "DIE VH4": (80, "Presence"),
        }
        self.assertEqual(set(models), set(editor.AMPS))
        air = self.device.air
        air.sync_knobs = True
        raw = bytearray(unpack(NATIVE))
        for name, (cc, control) in models.items():
            with self.subTest(model=name):
                raw[11] = editor.AMPS.index(name)
                controls = editor.SLOTS[2]["models"][raw[11]]["controls"]
                offset = next(p["offset"] for p in controls if p["name"] == control)
                other = {k: 127 for k in (14, 15, 80) if k != cc}
                self.assertEqual(panel_values(raw, editor.SLOTS, other), {})
                air.knobs.clear()
                for value in range(128):
                    air.receive(None, bytes([128, 128, 176, cc, value]))
                    expected = round(value * 100 / 127)
                    if control == "Bright":
                        expected = 0 if value < 64 else 127
                    self.assertEqual(panel_values(raw, editor.SLOTS, air.knobs),
                                     {offset: expected})

    def test_knob_sync_no_feedback_or_stale_write(self):
        with self.client.websocket_connect(f"{editor.ORIGIN.replace('http:', 'ws:')}/live?master=25&knobs=1", headers={"origin":editor.ORIGIN}) as ws:
            initial = ws.receive_json()
            self.assertTrue(initial["syncKnobs"])
            air = self.device.air
            self.device.writes.clear()
            def turn(data):
                ws.portal.call(air.receive, None, bytes.fromhex(data))
            turn("80 80 b0 4f 48")
            self.assertEqual(ws.receive_json(), {"channel":5, "knobRevision":1, "knobs":{"12":57}})
            turn("80 80 b0 51 22")
            self.assertEqual(ws.receive_json()["knobs"], {"13":27})
            self.assertEqual((air.master,air.source_level), (25,27))
            ws.send_json({"live":initial["qr"],"knobRevision":0})
            self.assertTrue(ws.receive_json()["staleLive"])
            self.assertEqual(self.device.writes, [])
            draft = bytearray(unpack(initial["qr"]))
            draft[12:15] = bytes([57,27,39])
            ws.send_json({"live":editor.pack(draft),"knobRevision":2})
            self.assertEqual(ws.receive_json()["blocks"],["AMP"])
            self.assertEqual([p[3] for p in self.device.writes],[13])
            ws.send_json({"syncKnobs":False})
            ws.send_json({"previewChannel":2})
            self.assertIn("preview",ws.receive_json())
            turn("80 80 b0 4f 61")
            ws.send_json({"read":True})
            check = ws.receive_json()
            self.assertEqual(unpack(check["working"]), bytes(draft))
            self.assertEqual(check["qr"], initial["qr"])
            ws.send_json({"syncKnobs":True})
            ws.send_json({"previewChannel":2})
            ws.receive_json()
            turn("80 80 b0 57 55")
            self.assertEqual(ws.receive_json()["knobs"], {"34":67})

    def test_pattern_and_tap_feedback(self):
        air = self.device.air
        with self.client.websocket_connect(editor.ORIGIN.replace("http:", "ws:") +
                "/live?master=25&knobs=1", headers={"origin": editor.ORIGIN}) as ws:
            ws.receive_json()
            self.device.writes.clear()
            def replay(seq):
                for code in seq.split():
                    air.receive(None, bytes.fromhex("8080b0" + code))
            for seq, expected in [
                ("7b03", {"style":3}),
                ("6306 6226 06 7b04", {"style":4}),
                ("6306 6226 0633 2619 7b05", {"style":5, "bpm":120}),
                ("6306 6226 0621 2675", {"bpm":93}),
                ("6306 6226 0600 2600", {"bpm":40}),
                ("6306 6226 067f 267f", {"bpm":239}),
            ]:
                ws.portal.call(replay, seq)
                self.assertEqual(ws.receive_json(), {"drumPanel":expected})
            self.assertFalse(self.device.writes)

    def test_tempo_validation(self):
        air = self.device.air
        def feed(seq):
            for code in seq.split():
                air.receive(None, bytes.fromhex("8080b0" + code))
        feed("6306 6226 0633 2619 7b05")
        air.sync_knobs = True
        feed("7b0b 6206 6326 0633 2619 6305 6226 0633 2619")
        feed("6306 6226 0633 2680 2619")
        with patch.object(ble_probe, "perf_counter", return_value=1):
            feed("6306 6226 0633")
        with patch.object(ble_probe, "perf_counter", return_value=2):
            feed("2619")
        self.assertFalse(air.drum_panel)
        for bpm in range(40,240):
            raw = (bpm - 40) * 16384 // 200
            feed(f"6306 6226 06{raw >> 7:02x} 26{raw & 127:02x}")
            self.assertEqual(air.drum_panel.pop("bpm"), bpm)

    def test_drum_panel(self):
        air = self.device.air
        air.receive(None, bytes.fromhex("80 80 b0 7d 32"))
        self.assertFalse(air.drum_panel)
        with self.client.websocket_connect(editor.ORIGIN.replace("http:", "ws:") +
                "/live?master=25&knobs=1", headers={"origin": editor.ORIGIN}) as ws:
            ws.receive_json()
            self.device.writes.clear()
            before = air.master, air.source_level
            def turn(cc, value):
                ws.portal.call(air.receive, None, bytearray([128, 128, 176, cc, value]))
            turn(122, 1)
            turn(125, 128)
            for cc, raw, event in [(122,127,dict(playing=True)), (125,33,dict(level=26)),
                                   (125,0,dict(level=0)), (125,127,dict(level=100)),
                                   (122,0,dict(playing=False))]:
                turn(cc, raw)
                self.assertEqual(ws.receive_json(), {"drumPanel": event})
            self.assertEqual(before, (air.master, air.source_level))
            self.assertFalse(self.device.writes)
            ws.send_json({"drums":{"action":"edit","level":10}})
            self.assertIn("drums", ws.receive_json())
            turn(125, 12)
            turn(79, 72)
            self.assertEqual(ws.receive_json()["knobRevision"], 1)

    def test_knob_echo_and_invalid_messages(self):
        air = self.device.air
        air.sync_knobs = True
        with patch.object(ble_probe,"perf_counter",return_value=1):
            air.recent_writes[bytes([81,25])] = 0.9
            air.receive(None,bytes.fromhex("80 80 b0 51 19"))
            for data in ("80 80 b0 51 80","80 80 b0 51","80 80 b1 51 01","80 80 b0 7f 7e"):
                air.receive(None,bytes.fromhex(data))
            self.assertFalse(air.knobs)
            air.receive(None,bytes.fromhex("80 80 b0 51 00"))
            self.assertEqual(air.knobs,{81:0})

    def test_connect_uses_browser_master_without_default_volume_step(self):
        for master,code in [(0,0),(5,5),(25,28)]:
            self.device = FakeMidi()
            with patch.object(ble_probe, "connect", self.device.connect), self.client.websocket_connect(
                    f"{editor.ORIGIN.replace('http:', 'ws:')}/live?master={master}", headers={"origin":editor.ORIGIN}) as ws:
                reply = ws.receive_json()
                self.assertEqual((reply["master"],reply["sourceLevel"]),(master,90))
                self.assertEqual(self.device.writes,[bytes([128,128,176,81,code])])

    def test_firmware_status(self):
        with self.open() as ws:
            self.assertEqual(ws.receive_json()["firmwareVersion"], "2.3")
            ws.send_json({"recallChannel": 2})
            self.assertEqual(ws.receive_json()["firmwareVersion"], "2.3")
            self.device.version = 22
            ws.send_json({"read": True})
            result = ws.receive_json()
            self.assertIn("firmware", result["error"])
            self.assertNotIn("firmwareVersion", result)
            self.assertIsNone(self.device.air.firmware_version)

    def test_startup_amp_channel(self):
        for target in range(8):
            device = FakeMidi()
            device.channel = 1  # Physical channel 2 at power-on.
            query = "?master=25" + (f"&startupAmpChannel={target}" if target else "")
            with patch.object(ble_probe, "connect", device.connect), self.client.websocket_connect(
                    editor.ORIGIN.replace("http:", "ws:") + "/live" + query, headers={"origin": editor.ORIGIN}) as ws:
                first = ws.receive_json()
                self.assertEqual(first["firmwareVersion"], "2.3")
                expected = target or 2
                self.assertEqual((first["channel"], device.channel), (expected, expected-1))
                self.assertEqual(first["master"], 25)
                writes = [tuple(p[3:]) for p in device.writes]
                self.assertEqual(writes, [(81, 28)] + (
                    [(49, target-1), (81, 28), (81, 28)] if expected != 2 else []))
                ws.send_json({"recallChannel": 3})
                ws.receive_json()
                ws.send_json({"read": True})
                self.assertEqual(ws.receive_json()["channel"], 3)

    def test_startup_amp_validation(self):
        for query in ["startupAmpChannel=1", "master=25&startupAmpChannel=8",
                      "master=25&startupAmpChannel=0", "master=25&startupAmpChannel=bad"]:
            with self.client.websocket_connect(editor.ORIGIN.replace("http:", "ws:") + "/live?" + query, headers={"origin": editor.ORIGIN}) as ws:
                self.assertIn("error", ws.receive_json())
                self.assertFalse(self.device.writes)

    def test_bad_initial_master_does_not_write(self):
        with self.client.websocket_connect(f"{editor.ORIGIN.replace('http:', 'ws:')}/live?master=101",
                                           headers={"origin":editor.ORIGIN}) as ws:
            self.assertIn("error",ws.receive_json())
            self.assertFalse(self.device.writes)

    def test_drums(self):
        with self.open() as ws:
            self.assertTrue(ws.receive_json()["supportsDrums"])
            settings = dict(action="start", style=5, bpm=140, level=10)
            for command in (settings, dict(settings, action="apply"), "stop"):
                ws.send_json({"drums": command})
                self.assertEqual(ws.receive_json(), {"drums": command})
            setup = [(125, 12), (123, 5), (98, 6), (99, 38), (6, 64), (38, 0)]
            expected = setup + [(122, 127)] + setup + [(122, 0)]
            self.assertEqual(self.device.writes, [bytes([128, 128, 176, *cc]) for cc in expected])
            self.assertIsNone(self.device.air.source_level)
            for bad in (dict(bpm=240), dict(level=-1), dict(style=11), dict(style=True), dict(action="save")):
                with self.assertRaises(ble_probe.AirError):
                    ble_probe.drum_packets(settings | bad)

    def test_pattern_restores_tempo_without_restarting(self):
        with self.open() as ws:
            ws.receive_json()
            ws.send_json({"drums": dict(action="start", style=5, bpm=120, level=10)})
            ws.receive_json()
            self.device.writes.clear()
            change = {"drums": dict(action="edit", style=3, bpm=120)}
            ws.send_json(change)
            self.assertEqual(ws.receive_json(), change)
            expected = [(123, 3), (98, 6), (99, 38), (6, 51), (38, 25)]
            self.assertEqual(self.device.writes, [bytes([128, 128, 176, *cc]) for cc in expected])

    def test_independent_drum_edits(self):
        with self.open() as ws:
            self.assertTrue(ws.receive_json()["drumEdits"])
            for field, value, expected in [
                ("level", 0, [(125, 0)]), ("level", 100, [(125, 127)]),
                ("bpm", 140, [(98, 6), (99, 38), (6, 64), (38, 0)]),
                ("style", 10, [(123, 10)])]:
                self.device.writes.clear()
                message = {"drums": {"action": "edit", field: value}}
                ws.send_json(message)
                self.assertEqual(ws.receive_json(), message)
                self.assertEqual(self.device.writes, [bytes([128, 128, 176, *cc]) for cc in expected])
            for fields in ({}, {"bpm": 240}, {"level": True}, {"style": -1}, {"cc": 1}):
                with self.assertRaises(ble_probe.AirError):
                    ble_probe.drum_packets(dict(action="edit", **fields))

    def test_read_gain_and_refresh(self):
        with self.open() as ws:
            self.assertEqual(ws.receive_json()["qr"], NATIVE)
            self.assertFalse(self.device.writes)
            for value in (20, 70):
                ws.send_json({"control": "Gain", "value": value})
                reply = ws.receive_json()
                self.assertEqual((reply["control"], reply["sent"]), ("Gain", value))
                for field in ("checkMs", "writeMs"):
                    self.assertGreaterEqual(reply[field], 0)
            ws.send_json({"read": True})
            self.assertEqual(ws.receive_json()["channel"], 5)
        self.assertEqual(self.device.writes[0][-2:], bytes([81,28]))
        self.assertEqual(self.device.writes[1:], [bytes([128,128,176,79,v]) for v in (25,88)])

    def test_channel_changed(self):
        with self.open() as ws:
            ws.receive_json()
            self.device.channel = 1
            ws.send_json({"control": "Gain", "value": 25})
            self.assertIn("Channel changed", ws.receive_json()["error"])
        self.assertFalse(self.device.writes)

    def test_invalid(self):
        invalid = [{"control":"Gain","value":v} for v in (True, -1, 101, 1.5)]
        for msg in invalid + [{"save": True}, {"control":"Bright", "value":127}]:
            with self.open() as ws:
                ws.receive_json()
                ws.send_json(msg)
                self.assertIn("error", ws.receive_json())
        self.assertFalse(self.device.writes)

    def test_all_amp_controls(self):
        codes = dict(Gain=79, Contour=79, Level=81, Bass=13, Middle=14, Treble=15,
                     Bright=80, Presence=80, MidFreq=80, Cut=80)
        count = 0
        for index, model in enumerate(editor.SLOTS[2]["models"]):
            patch_data = bytearray(self.device.patch)
            patch_data[9] = index
            self.device.patch = bytes(patch_data)
            with self.open() as ws:
                controls = ws.receive_json()["controls"]
                self.assertEqual(controls, [p["name"] for p in model["controls"]])
                for name in controls:
                    value = {"Bright":127, "Contour":64}.get(name, 50)
                    ws.send_json({"control":name, "value":value})
                    self.assertEqual(ws.receive_json()["sent"], value)
                    expected = 15 if name == "Level" else 63 if value == 50 else value
                    self.assertEqual(self.device.writes[-1], bytes([128,128,176,codes[name],expected]))
                    count += 1
        self.assertEqual(count, 75)

    def test_switch_positions(self):
        for name, values in (("Bright", (0,127)), ("Contour", (0,64,127))):
            for v in values:
                self.assertEqual(ble_probe.amp_packet(name, v)[-1], v)
            with self.assertRaises(ble_probe.AirError):
                ble_probe.amp_packet(name, 56)

    def test_origin(self):
        for origin in ("null", "https://example.org"):
            with self.assertRaises(WebSocketDisconnect), self.open(origin):
                self.fail("Accepted external origin")

    def test_incomplete(self):
        frame = bytes([128,128,240,7,4,64]) + bytes(12) + bytes([128,247])
        with self.assertRaises(ValueError):
            ble_probe.assemble([frame]*4, 4)


class TransferTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        self.device = FakeMidi()
        self.enterContext(patch.object(ble_probe, "connect", self.device.connect))
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(editor, "SAVED", Path(directory)))
        self.client = self.enterContext(TestClient(editor.app, base_url=editor.ORIGIN))
        self.ws = self.enterContext(self.client.websocket_connect(
            f"{editor.ORIGIN.replace('http:', 'ws:')}/live", headers={"origin":editor.ORIGIN}))
        self.ws.receive_json()
        self.raw = bytearray(unpack(NATIVE))
        self.raw[12] = 33
        self.qr = editor.pack(self.raw)

    def call(self, **data):
        self.ws.send_json(data)
        return self.ws.receive_json()

    def prepare(self):
        self.assertFalse(self.call(send=self.qr)["restored"])
        return self.call(prepare=self.qr)["ticket"]

    def test_catalog(self):
        from preset_transfer import groups
        for card in [*editor.catalog(), early_fixture()]:
            data = editor.validate(card["qr"])
            if data[1] == 1:
                with self.assertRaises(ble_probe.AirError):
                    groups(data, editor.SLOTS)
            else:
                plan = groups(data, editor.SLOTS)
                self.assertEqual(len(plan[1:-1]), 7)
                self.assertEqual(plan[0], [(81,0)])
                self.assertEqual(plan[3][:2], [(75,data[11]),(81,0)])
                self.assertEqual(plan[-1], [(81,data[13]*25*127//10000)])
                self.assertTrue(all(v == 0 for g in plan[:-1] for cc,v in g if cc==81))
                self.assertTrue(all(cc < 127 and 0 <= n <= 127 for g in plan for cc,n in g))

    def test_restore(self):
        self.call(send=self.qr)
        self.assertTrue(self.call(restore=True)["restored"])
        codes = [list(p[-2:]) for p in self.device.writes]
        self.assertIn([75,7],codes)
        self.assertIn([79,41],codes)
        self.assertIn([79,101],codes)
        self.assertEqual([v for cc,v in codes if cc==81], [0,0,28,0,0,28])
        self.assertNotIn([127,126],codes)
        self.assertIn("error",self.call(prepare=NATIVE))

    def test_cancel(self):
        ticket = self.prepare()
        self.ws.send_json({"cancel":True})
        self.assertIn("error",self.call(confirmOriginal=ticket))
        self.assertFalse(list(editor.saved()))
        self.assertFalse(any(p[3]==127 for p in self.device.writes))

    def test_changed_channel(self):
        ticket = self.prepare()
        self.device.channel = 2
        self.assertIn("error",self.call(confirmOriginal=ticket))
        self.assertFalse(any(p[3]==127 for p in self.device.writes))

    def test_mismatch(self):
        ticket = self.prepare()
        self.assertIn("unverified", self.call(confirmOriginal=ticket)["error"])
        self.assertEqual(next(editor.saved())["qr"], NATIVE)

    def test_hover_preserves_channel_and_save_ticket(self):
        token = self.prepare()
        self.device.writes.clear()
        reply = self.call(previewChannel=2)
        self.assertEqual(reply["preview"]["channel"], 2)
        self.assertEqual(self.device.channel, 4)
        self.assertEqual(self.device.writes, [])
        self.assertIn("unverified", self.call(confirmOriginal=token)["error"])

    def test_hover_timeout_is_nonfatal(self):
        with patch.object(self.device.air, "read_channel", side_effect=TimeoutError):
            self.assertIsNone(self.call(previewChannel=3)["preview"])
        self.assertEqual(self.call(read=True)["channel"], 5)
        self.assertFalse(self.device.writes)

    def test_obsolete_audition_cannot_switch_or_transfer(self):
        self.assertIn("error", self.call(auditionChannel=7))
        self.assertEqual(self.device.channel, 4)
        self.assertFalse(self.device.writes)

    def test_legacy_recall_blocked(self):
        self.assertIn("error",self.call(selectChannel=7))
        self.assertFalse(self.device.writes)

    def test_physical_recall_all_slots(self):
        for number in range(1, 8):
            self.device.writes.clear()
            reply = self.call(recallChannel=number)
            self.assertTrue(reply["physicalRecall"] and reply["switched"])
            self.assertEqual((reply["channel"], self.device.channel), (number, number-1))
            self.assertEqual(reply["working"], reply["qr"])
            self.assertEqual([tuple(p[3:]) for p in self.device.writes],
                             [(49, number-1), (81, 28), (81, 28)])
        self.device.writes.clear()
        self.assertEqual(self.call(recallChannel=7), {"unchangedChannel": 7})
        self.assertFalse(self.device.writes)

    def test_physical_recall_pair_and_master(self):
        raw = bytearray(unpack(editor.resolve("master-of-puppets")["qr"]))
        self.assertEqual(raw[12:14], bytes([80,90]))
        self.device.channels[6] = bytes(raw[2:]) + bytes(8)
        self.call(master=5)
        self.call(previewChannel=7)
        self.device.trace.clear()
        reply = self.call(recallChannel=7)
        self.assertEqual((reply["master"],reply["sourceLevel"]), (5,90))
        self.assertEqual(unpack(reply["qr"])[2:], raw[2:])
        trace = self.device.trace
        self.assertEqual(trace[0][0][8:-2], bytes([112,22,0]))  # source guard only
        self.assertEqual(trace[1:3], [(bytes([128,128,176,49,6]),False),
                                     (bytes([128,128,176,81,5]),False)])
        self.assertEqual(trace[3][0][8:-2],bytes([112,22,0]))
        self.assertEqual(trace[4], (bytes([128,128,176,81,5]),True))
        self.assertEqual([p[8:-2] for p,_ in trace[5:]],
                         [bytes([112,6,6])]*2 + [bytes([112,22,0])])
        self.call(master=4)
        self.assertEqual(self.device.writes[-1][3:], bytes([81,4]))
        self.call(master=0)
        self.device.writes.clear()
        self.call(recallChannel=5)
        self.assertEqual([tuple(p[3:]) for p in self.device.writes], [(49,4),(81,0),(81,0)])

    def test_physical_recall_replaces_temporary_level_and_ticket(self):
        self.raw[13] = 0
        self.qr = editor.pack(self.raw)
        token = self.prepare()
        patch_data = bytearray(self.device.patch)
        patch_data[11] = 20
        self.device.channels[2] = bytes(patch_data)
        self.device.writes.clear()
        self.assertEqual(self.call(recallChannel=3)["sourceLevel"],20)
        self.assertEqual([tuple(p[3:]) for p in self.device.writes], [(49,2),(81,6),(81,6)])
        self.assertIn("error", self.call(confirmOriginal=token))
        self.assertFalse(list(editor.saved()))

    def test_physical_recall_invalid_destination_does_not_switch(self):
        invalid = bytearray(self.device.patch)
        invalid[11] = 101
        self.device.channels[6] = bytes(invalid)
        self.assertIn("error", self.call(recallChannel=7))
        self.assertFalse(self.device.writes)

    def test_physical_recall_stale_preview_mutes_on_mismatch(self):
        self.call(previewChannel=7)
        self.device.channels[6] = bytes(self.raw[2:])+bytes(8)
        self.assertIn("changed during recall", self.call(recallChannel=7)["error"])
        self.assertEqual(self.device.writes[-1][3:],bytes([81,0]))
        self.assertIsNone(self.device.air.snapshot)

    def test_physical_recall_lost_level_mutes_without_retrying_selection(self):
        write = self.device.write_gatt_char
        async def fail(uuid, packet, response):
            if packet[2:4] == bytes([176,81]) and not response:
                raise OSError("write dropped")
            await write(uuid,packet,response)
        self.device.write_gatt_char = fail
        self.assertEqual("Could not verify the amp or preset. Reconnect and try again.", self.call(recallChannel=7)["error"])
        self.assertEqual([tuple(p[3:]) for p in self.device.writes],[(49,6),(81,0)])

    def test_physical_recall_no_confirmation_mutes(self):
        with patch.object(self.device.air, "selected", return_value=4):
            self.assertIn("not confirmed",self.call(recallChannel=7)["error"])
        self.assertEqual([tuple(p[3:]) for p in self.device.writes],[(49,6),(81,28),(81,0)])

    def test_delayed_recall_echo_reapplies_current_level(self):
        self.call(recallChannel=7)
        self.call(master=0)
        self.device.writes.clear()
        self.device.air.receive(None, bytes([128,128,176,49,6]))
        self.assertEqual(self.call(previewChannel=2)["previewChannel"], 2)
        self.assertEqual([tuple(p[3:]) for p in self.device.writes],[(81,0)])

    def test_channel_seven_high_gain_at_five_percent(self):
        tone = bytearray(unpack(editor.resolve("master-of-puppets")["qr"]))
        tone[12:14] = bytes([80,90])
        self.device.channels[6] = bytes(tone[2:])+bytes(8)
        self.call(master=5)
        self.device.writes.clear()
        reply=self.call(recallChannel=7)
        self.assertEqual(unpack(reply["qr"])[12:14],bytes([80,90]))
        commands=[tuple(p[3:]) for p in self.device.writes]
        self.assertEqual(commands,[(49,6),(81,5),(81,5)])
        self.assertEqual(self.device.channel,6)
        self.device.writes.clear()
        tone[0]=11
        tone[12]=79
        self.call(live=editor.pack(tone))
        self.assertEqual([tuple(p[3:]) for p in self.device.writes],[(79,100)])
        self.assertEqual(self.call(master=4)["sourceLevel"],90)
        self.assertEqual(tuple(self.device.writes[-1][3:]),(81,4))
        self.assertEqual(self.call(restore=True)["applied"]["qr"],reply["qr"])

    def test_unreadable_destination_never_switches(self):
        with patch.object(self.device.air, "read_channel", side_effect=TimeoutError):
            self.assertIn("error",self.call(recallChannel=7))
        self.assertFalse(self.device.writes)

    def test_low_master_switch_then_slider(self):
        self.call(master=5)
        self.assertEqual(self.device.writes[-1][-2:], bytes([81,5]))
        patch = bytearray(self.device.patch)
        patch[11] = 100
        self.device.channels[6] = bytes(patch)
        self.assertEqual(self.call(recallChannel=7)["sourceLevel"], 100)
        self.assertEqual(self.device.writes[-1][-2:], bytes([81,6]))
        self.call(master=4)
        self.assertEqual(self.device.writes[-1][-2:], bytes([81,5]))
        self.call(master=0)
        self.device.writes.clear()
        self.call(recallChannel=5)
        self.assertTrue(all(p[4]==0 for p in self.device.writes if p[3]==81))

    def test_zero_temporary_level_never_falls_back_to_saved_level(self):
        self.raw[13] = 0
        self.call(send=editor.pack(self.raw))
        self.assertEqual(self.call(master=5)["sourceLevel"],0)
        self.assertEqual(self.device.writes[-1][-2:],bytes([81,0]))

    def test_switch_write_failure_still_attempts_zero(self):
        self.call(send=self.qr)
        token=self.call(prepare=self.qr,destination=7)["ticket"]
        self.device.writes.clear()
        write = self.device.write_gatt_char
        async def fail(uuid,packet,response):
            await write(uuid,packet,response)
            if packet[2:4]==bytes([176,49]):
                raise OSError("switch write failed")
        self.device.write_gatt_char = fail
        self.assertEqual("Could not verify the amp or preset. Reconnect and try again.",self.call(confirmOriginal=token)["error"])
        self.assertEqual([tuple(p[3:]) for p in self.device.writes],[(81,0),(49,6),(81,0)])

    def test_physical_channel_notice(self):
        self.call(master=5)
        for index, event in [(6, [176,49,6]), (4, [192,4])]:
            self.device.writes.clear()
            self.device.channel = index
            self.device.air.receive(None, bytes([128,128,*event]))
            reply = self.ws.receive_json()
            self.assertTrue(reply["externalChannel"])
            self.assertEqual(reply["channel"], index+1)
            self.assertEqual([tuple(p[3:]) for p in self.device.writes], [(81,0),(81,5)])

    def test_unconfirmed_switch_never_raises_level(self):
        self.call(send=self.qr)
        token=self.call(prepare=self.qr,destination=7)["ticket"]
        self.device.writes.clear()
        with patch.object(self.device.air, "selected", return_value=4):
            self.assertIn("error",self.call(confirmOriginal=token))
        self.assertEqual([tuple(p[3:]) for p in self.device.writes], [(81,0),(49,6),(81,0),(81,0)])

    def test_invalid_channel(self):
        for number in (0, 8, True, 1.5, "1"):
            with self.assertRaises(ble_probe.AirError):
                editor.channel_index(number)

    def test_destination_changed_before_confirm(self):
        self.call(send=self.qr)
        self.device.writes.clear()
        token = self.call(prepare=self.qr, destination=2)["ticket"]
        self.device.channels[1] = self.raw[2:]+bytes(8)
        self.assertIn("error", self.call(confirmOriginal=token))
        self.assertEqual(self.device.writes, [])

    def test_reselect_invalidates_previous_ticket(self):
        token = self.prepare()
        self.device.writes.clear()
        self.call(prepare=self.qr, destination=6)
        self.assertIn("error", self.call(confirmOriginal=token))
        self.assertEqual(self.device.writes, [])

    def test_save_other_channel(self):
        from preset_transfer import SAVE
        other = bytearray(self.device.patch)
        other[10] = 42
        self.device.channels[1] = bytes(other)
        self.call(send=self.qr)
        self.device.writes.clear()
        token = self.call(prepare=self.qr, destination=2)["ticket"]
        self.assertEqual(self.device.writes, [])
        write = self.device.write_gatt_char
        async def simulate(uuid, packet, response):
            if packet == SAVE:
                self.assertEqual(self.device.channel, 1)
                backup = next(editor.saved())
                self.assertEqual(unpack(backup["qr"])[12], 42)
                self.assertIn("CH 2", backup["title"])
                stored = bytearray(self.raw[2:])+bytes(8)
                self.device.channels[1] = bytes(stored)
            await write(uuid,packet,response)
        self.device.write_gatt_char = simulate
        result = self.call(confirmOriginal=token,previousName="Previous tone")
        self.assertIn("CH 2 · Previous tone · ",result["backup"]["title"])
        self.assertEqual(result["saved"]["channel"], 2)
        self.assertEqual(self.device.writes.count(SAVE), 1)
        self.assertEqual(self.device.patch, unpack(NATIVE)[2:]+bytes(8))

    def test_save_once(self):
        from preset_transfer import SAVE
        ticket = self.prepare()
        stored = bytearray(self.raw)
        write = self.device.write_gatt_char
        async def simulate(uuid, packet, response):
            if packet == SAVE:
                self.assertEqual(next(editor.saved())["qr"], NATIVE)
                self.device.patch = bytes(stored[2:])+bytes(8)
            await write(uuid,packet,response)
        self.device.write_gatt_char = simulate
        self.assertEqual(self.call(confirmOriginal=ticket)["saved"]["qr"],editor.pack(stored))
        self.assertEqual([p[4] for p in self.device.writes if p[3]==81], [0,0,28,0,0,28,114,28])
        self.assertIn("error",self.call(confirmOriginal=ticket))
        self.assertEqual(self.device.writes.count(SAVE),1)

    def test_save_restores_zero_even_if_write_fails(self):
        from preset_transfer import SAVE
        self.call(master=0)
        ticket = self.prepare()
        write = self.device.write_gatt_char
        async def fail_save(uuid, packet, response):
            if packet == SAVE:
                raise OSError("Simulated failure")
            await write(uuid, packet, response)
        self.device.write_gatt_char = fail_save
        self.assertIn("unverified",self.call(confirmOriginal=ticket)["error"])
        self.assertEqual([p[4] for p in self.device.writes if p[3]==81][-2:], [114,0])

    def test_old_confirmation_cannot_raise_level(self):
        ticket = self.prepare()
        self.device.writes.clear()
        reply = self.call(confirm=ticket)
        self.assertTrue(reply["saveRejected"])
        self.assertIn("F5",reply["error"])
        self.assertTrue(self.call(confirmOriginal=ticket)["saveRejected"])
        self.assertIn("ticket",self.call(prepare=self.qr))
        self.assertFalse(self.device.writes)

    def test_master_before_send_and_live(self):
        self.raw[13] = 100
        self.assertEqual(self.call(master=10)["master"],10)
        self.assertEqual(self.device.writes[-1][-2:],bytes([81,11]))
        self.call(send=editor.pack(self.raw))
        self.assertEqual(self.device.writes[-1][-2:], bytes([81,12]))
        self.call(master=25)
        self.assertEqual(self.device.writes[-1][-2:], bytes([81,31]))
        self.call(control="Level", value=80)
        self.assertEqual(self.device.writes[-1][-2:], bytes([81,25]))
        self.call(master=0)
        self.call(restore=True)
        self.assertTrue(all(p[-1]==0 for p in self.device.writes[-3:] if p[3]==81))
        self.call(master=25)
        self.assertEqual(self.device.writes[-1][-2:],bytes([81,28]))

    def test_master_invalidates_confirmation(self):
        token = self.prepare()
        self.call(master=15)
        self.assertIn("error",self.call(confirmOriginal=token))
        self.assertFalse(any(p[3]==127 for p in self.device.writes))

    def test_zero_button_before_audition(self):
        self.call(master=0)
        self.assertEqual(self.device.writes[-1][-2:],bytes([81,0]))
        self.call(master=0, zeroNow=True)
        self.call(master=0, zeroNow=True)
        self.assertEqual(self.device.writes,[bytes([128,128,176,81,0])]*3)
        self.call(master=10)
        self.assertEqual(self.device.writes[-1][-2:],bytes([81,11]))

    def test_invalid_master(self):
        for v in (True,-1,101,25.3,"25",None):
            with self.assertRaises(ble_probe.AirError):
                ble_probe.amp_packet("Level",100,v)

    def test_master_of_puppets(self):
        qr=next(c["qr"] for c in editor.catalog() if c["slug"]=="master-of-puppets")
        level=unpack(qr)[13]
        self.assertEqual(level,90)
        self.call(send=qr)
        self.assertEqual([p[4] for p in self.device.writes if p[3]==81],[0,0,28])
        self.assertEqual(self.call(prepare=qr)["storedLevel"],90)


    def test_live_every_model_and_control(self):
        from preset_transfer import live_groups
        from ble_probe import DEFAULT_MASTER
        ccs = {3:23,4:24,7:21,8:17,9:10,12:79,13:81,14:13,15:14,16:15,17:80,
               20:11,23:51,24:52,25:55,28:30,29:31,30:85,33:86,34:87,35:34}
        count = 0
        for slot in editor.SLOTS:
            for index, model in enumerate(slot["models"]):
                blank = bytearray(42)
                blank[:2] = bytes([11,2])
                if slot["model"]:
                    blank[slot["model"]] = index
                for p in model["controls"]:
                    k = p["offset"]
                    value = {"Bright":127,"Contour":64,"Mode":127,"Boost":127,"Type":96}.get(p["name"],50)
                    data = blank.copy()
                    data[k] = value
                    editor.validate(editor.pack(data))
                    plan, labels = live_groups(blank,data,editor.SLOTS,DEFAULT_MASTER)
                    with self.subTest(slot=slot["slot"], model=index, knob=p["name"]):
                        self.assertEqual(labels, [slot["slot"]])
                        code = 15 if k == 13 else 63 if value == 50 else value
                        self.assertEqual(plan,[[(ccs[k],code)]])
                    count += 1
        self.assertEqual(count,172)

    def test_live_models_and_bypass(self):
        self.call(send=NATIVE)
        data = bytearray(unpack(NATIVE))
        def update(offset, value):
            data[offset] = value
            self.device.writes.clear()
            result = self.call(live=editor.pack(data))
            self.assertIn("live",result)
            return [(p[3],p[4]) for p in self.device.writes]

        for offset,cc in [(2,22),(5,84),(21,56),(26,28),(31,36)]:
            if data[offset]:
                self.assertEqual(update(offset,0),[(cc,0)])
            self.assertEqual(update(offset,127),[(cc,127)])
            self.assertEqual(update(offset,0),[(cc,0)])
        for offset,selector,enable,model in [(6,12,84,4),(22,58,56,2),(27,88,28,1),(32,37,36,2)]:
            cmds = update(offset,model)
            self.assertEqual(cmds[0],(selector,model))
            self.assertEqual(cmds[-1],(enable,0))
        update(5,127)
        self.assertEqual(update(6,2),[(84,0),(12,2),(21,107),(17,106),(84,127)])
        amp = update(11,1)
        self.assertEqual(amp[:3],[(81,0),(75,1),(81,0)])
        self.assertEqual(amp[-1],(81,28))
        self.assertEqual(update(19,6),[(81,0),(71,6),(11,60),(81,28)])
        self.assertEqual(update(19,6),[])
        self.assertEqual(self.call(prepare=editor.pack(data))["amp"],"Deluxe Rvb")

    def test_live_rejects_channel_change(self):
        self.device.channel=1
        self.assertIn("error", self.call(live=self.qr))
        self.assertFalse(self.device.writes)

    def test_indexed_read_keeps_temporary_model(self):
        self.raw[11]=2
        self.call(live=editor.pack(self.raw))
        saved=self.call(read=True)
        self.assertEqual(saved["qr"], NATIVE)
        self.assertEqual(saved["working"], editor.pack(self.raw))
        self.device.writes.clear()
        self.call(live=NATIVE)
        self.assertIn(bytes([128,128,176,75,7]),self.device.writes)

    def test_live_round_trip_with_master_zero(self):
        self.call(master=0)
        self.call(send=NATIVE)
        for c in editor.catalog():
            if unpack(c["qr"])[1]==2:
                self.assertIn("live",self.call(live=c["qr"]))
        self.assertTrue(all(p[3]!=127 and (p[3]!=81 or p[4]==0) for p in self.device.writes))

    def test_live_level_while_silent(self):
        self.call(master=0)
        self.raw[13]=70
        self.call(live=editor.pack(self.raw))
        self.assertEqual(self.device.writes[0][-2:],bytes([81,0]))
        self.raw[13]=30
        self.call(live=editor.pack(self.raw))
        self.assertTrue(all(p[3]!=81 or p[4]==0 for p in self.device.writes))
        self.call(master=25)
        self.assertEqual(self.device.writes[-1][-2:],bytes([81,9]))
