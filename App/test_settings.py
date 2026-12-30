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
        self.post(update=dict(limitMaster=False))
        settings = self.post(init=dict(master=4, favorites=[])).json()
        self.assertEqual(settings["master"], 31)
        self.assertFalse(settings["limitMaster"])
        self.assertEqual(settings["favorites"], ["one", "unknown"])
        self.assertEqual(settings, json.loads(self.path.read_text()))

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
