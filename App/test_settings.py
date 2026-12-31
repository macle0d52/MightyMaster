"""Settings storage and loopback API regression checks."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
import editor


class SettingsTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "settings.json"
        self.enterContext(patch.object(editor, "SETTINGS", self.path))
        self.client = self.enterContext(TestClient(editor.app, base_url=editor.ORIGIN,
            headers={"Origin": editor.ORIGIN, "X-Tone-Editor": "1"}))

    def post(self, **form):
        return self.client.post("/api/settings", json=form)

    def test_seed_once(self):
        self.assertEqual(self.post(init=None).json(), editor.DEFAULTS)
        self.assertFalse(self.path.exists())
        self.post(init=dict(master=31, favorites=["one", "one", "unknown"]))
        self.assertEqual(json.loads(self.path.read_text())["favorites"], [])
        self.post(update=dict(limitMaster=False, favorites=["one", "one", "unknown"]))
        settings = self.post(init=dict(master=4, favorites=[])).json()
        self.assertEqual(settings["master"], 31)
        self.assertFalse(settings["limitMaster"])
        self.assertEqual(settings["favorites"], ["one", "unknown"])
        self.assertEqual(settings, json.loads(self.path.read_text()))

    def test_startup_preferences(self):
        self.path.write_text('{"master": 12}')
        self.assertFalse(self.post(init={}).json()["autoConnect"])
        self.assertFalse(self.post(init=None).json()["keepPresetOnConnect"])
        self.assertEqual(self.post(update={"keepPresetOnConnect": 1}).status_code, 400)
        self.post(update={"keepPresetOnConnect": True})
        self.assertTrue(self.post(init=None).json()["keepPresetOnConnect"])
        self.assertEqual(self.post(init=None).json()["startupAmpChannel"], 1)
        for channel in range(8):
            self.post(update={"startupAmpChannel": channel})
            self.assertEqual(self.post(init=None).json()["startupAmpChannel"], channel)
        for invalid in [True, -1, 8, "1", None]:
            self.assertEqual(self.post(update={"startupAmpChannel": invalid}).status_code, 400)
        self.assertEqual(self.post(update={"autoConnect": 1}).status_code, 400)
        self.assertTrue(self.post(update={"autoConnect": True}).json()["autoConnect"])
        self.assertEqual(self.post(init={}).json()["startupMode"], "default")
        self.post(update=dict(startupMode="specific", startupPreset="example"))
        self.post(update=dict(lastPreset="another"))
        saved = self.post(init=None).json()
        self.assertEqual((saved["startupPreset"], saved["lastPreset"], saved["master"]),
                         ("example", "another", 12))
        for invalid in [dict(startupMode="invalid"), dict(lastPreset=True), dict(startupPreset="x"*513)]:
            self.assertEqual(self.post(update=invalid).status_code, 400)

    def test_server_port(self):
        self.path.write_text('{"master": 42}')
        self.assertEqual(self.post(init=None).json()["serverPort"], 8769)
        self.assertEqual(self.post(update={"serverPort": 18769}).json()["master"], 42)
        self.assertEqual(editor.ports.configured(self.path), 18769)
        for port in [True, "8769", 1023, 65536, 6000, 8769.5]:
            self.assertEqual(self.post(update={"serverPort": port}).status_code, 400)
        self.assertEqual(editor.ports.configured(self.path), 18769)

    def test_runtime_marker(self):
        marker = self.path.with_name("runtime.json")
        editor.ports.publish(18769, editor.INSTANCE, marker)
        editor.ports.unpublish("older", marker)
        self.assertEqual(json.loads(marker.read_text()),
                         dict(port=18769, instance=self.client.get("/health").json()["instance"]))
        editor.ports.unpublish(editor.INSTANCE, marker)
        self.assertFalse(marker.exists())

    def test_busy_port(self):
        with editor.ports.reserve(0) as busy:
            port = busy.getsockname()[1]
            with patch("builtins.input", return_value=""):
                with editor.ports.choose(port) as chosen:
                    self.assertNotEqual(chosen.getsockname()[1], port)
            with patch("builtins.input", side_effect=["invalid", "6000", "q"]):
                with self.assertRaises(SystemExit):
                    editor.ports.choose(port)

    def test_invalid_update(self):
        self.post(init={})
        before = self.path.read_bytes()
        for changes in [dict(master=True), dict(master=101), dict(limitMaster=0),
                        dict(favorites=[None]), dict(armed=True)]:
            self.assertEqual(self.post(update=changes).status_code, 400)
        self.assertEqual(self.path.read_bytes(), before)

    def test_corrupt_file(self):
        self.path.write_text("{")
        self.assertEqual(self.post(init={}).status_code, 400)
        self.assertEqual(self.post(update=dict(master=2)).status_code, 400)
        self.assertEqual(self.path.read_text(), "{")

    def test_foreign_origin(self):
        response = self.client.post("/api/settings", json={"init": {}},
                                    headers={"Origin": "https://example.com"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.path.exists())
