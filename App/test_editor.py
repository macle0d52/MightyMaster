"""Local editor acceptance tests with isolated file writes."""
import base64
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from air import catalog, decode, unpack
from compare_qr import read_qr
from test_native_qr import NATIVE, early_fixture
import editor


class EditorTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(editor.app, base_url=editor.ORIGIN, headers={
            "origin":editor.ORIGIN, "X-Tone-Editor":"1"})
        self.addCleanup(self.client.close)

    def test_layout(self):
        self.assertEqual(sum(len(s["models"]) for s in editor.SLOTS),61)
        for c in catalog():
            data = editor.validate(c["qr"])
            self.assertEqual(editor.pack(data), c["qr"])
            for slot, block in zip(editor.SLOTS, decode(c["qr"]), strict=True):
                m = slot["models"][data[slot["model"]] if slot["model"] else 0]
                self.assertEqual(m["name"], block["model"])
                params = {p["name"]: data[p["offset"]] for p in m["controls"]}
                if slot["slot"] == "IR":
                    params = {"Level (dB)":round((params["Level (dB)"]-50)*.12,1)}
                self.assertEqual(params, block["params"])

    def test_roundtrip(self):
        for qr in [NATIVE,catalog()[1]["qr"]]:
            response = self.client.post("/api/preview", json={"qr":qr})
            png = base64.b64decode(response.json()["png"].split(",")[1])
            self.assertEqual(read_qr(io.BytesIO(png)),qr)
            self.assertEqual(self.client.post("/api/import",content=png).json()["qr"],qr)
        self.assertEqual(self.client.post("/api/import",content=b"bad").status_code,400)

    def test_early_import_preserves_parameters(self):
        qr = early_fixture()["qr"]
        png = base64.b64decode(editor.preview(qr).split(",")[1])
        result = self.client.post("/api/import", content=png).json()
        self.assertEqual(result["earlySource"], qr)
        raw = unpack(qr)
        self.assertEqual(result["level"], raw[13])
        self.assertEqual(unpack(result["qr"]), bytes((6, 2)) + raw[2:])
        self.assertEqual(decode(result["qr"]), decode(qr))
        self.assertEqual(result["qr"], editor.resolve("mesa-jz")["qr"])
        with patch.object(editor, "read_payload", return_value=result["qr"]):
            self.assertEqual(self.client.post("/api/import", content=png).json(),
                             {"qr": result["qr"]})

    def test_early_import_rejects_invalid_source(self):
        for offset, value in [(0, 11), (1, 0), (1, 3), (11, 13), (13, 101)]:
            raw = bytearray(unpack(early_fixture()["qr"]))
            raw[offset] = value
            with patch.object(editor, "read_payload", return_value=editor.pack(raw)):
                self.assertEqual(self.client.post("/api/import", content=b"img").status_code, 400)

    def test_preview_rejects_invalid_data(self):
        for offset, value in [(0,1),(2,3),(11,13),(12,120),(19,25),(32,9)]:
            data = bytearray(unpack(NATIVE))
            data[offset] = value
            self.assertEqual(self.client.post("/api/preview",json={"qr":editor.pack(data)}).status_code,400)

    def test_channel_collection_is_independent_of_title(self):
        with TemporaryDirectory() as folder, patch.object(editor, "SAVED", Path(folder)):
            channels = editor.SAVED / "MightyAir"
            channels.mkdir()
            form = dict(title="Mighty Air · Channel 1", qr=NATIVE, section="Other", output="Any")
            for number in (7, 1):
                record = editor.save(dict(form, title=f"Mighty Air · Channel {number}"))
                path = editor.SAVED / (record["slug"]+".json")
                path.rename(channels / path.name)
            copy = editor.save(form)
            cards = self.client.get("/api/library").json()["cards"]
            self.assertEqual([c["slug"] for c in cards if c.get("saved")], [copy["slug"]])
            self.assertEqual([c["title"] for c in cards if c.get("mightyAir")],
                             ["Mighty Air · Channel 1 · Clean", "Mighty Air · Channel 7 · Bass Clean"])

    def test_trash_is_reversible_and_checks_identity(self):
        with TemporaryDirectory() as folder, patch.object(editor, "SAVED", Path(folder)):
            form = dict(qr=NATIVE,title="Keep my sound",section="Rhythm",output="Any")
            copy = editor.save(form)
            path = editor.SAVED / (copy["slug"]+".json")
            original = path.read_bytes()
            for preset in (copy, editor.catalog()[0]):
                identity = {key:preset[key] for key in ("slug","qr")}
                for invalid in (dict(identity,slug="../outside"),dict(identity,qr="changed")):
                    self.assertEqual(self.client.post("/api/trash",json=invalid).status_code,400)
                for action in ("trash","trash","restore","restore"):
                    response = self.client.post("/api/"+action,json=identity)
                    self.assertEqual(response.status_code,200)
                    library = self.client.get("/api/library").json()
                    for group in ("cards","trash"):
                        present = any(c["slug"]==preset["slug"] for c in library[group])
                        self.assertEqual(present,(group=="trash")==(action=="trash"))
                self.assertEqual(path.read_bytes(),original)

    def test_converted_collection_roundtrip(self):
        with TemporaryDirectory() as folder, patch.object(editor, "SAVED", Path(folder)):
            form = dict(qr=NATIVE,title="Personal",section="Other",output="Any")
            keep = editor.save(form)
            copy = self.client.post("/api/save",json=dict(form,converted=True)).json()
            path = editor.SAVED / "Converted" / (copy["slug"]+".json")
            self.assertTrue(path.is_file())
            self.assertEqual([c["slug"] for c in editor.saved()], [keep["slug"]])
            self.assertEqual([c["slug"] for c in editor.saved(converted=True)], [copy["slug"]])
            for action in ("trash","restore","trash"):
                state = self.client.post("/api/"+action,json=copy).json()
                group = "cards" if action=="restore" else "trash"
                self.assertTrue(any(c["slug"]==copy["slug"] and c["converted"] for c in state[group]))
            result = self.client.post("/api/clean",json=dict(confirm=True,trashRevision=state["trashRevision"]))
            self.assertEqual(result.status_code,200)
            self.assertFalse(path.exists())
            self.assertTrue((editor.SAVED/(keep["slug"]+".json")).is_file())

    def test_adapted_is_separate_from_converted(self):
        with TemporaryDirectory() as folder, patch.object(editor, "SAVED", Path(folder)):
            form = dict(qr=NATIVE,title="Trial",section="Other",output="Any")
            keep = editor.save(dict(form,converted=True))
            copy = self.client.post("/api/save",json=dict(form,adapted=True)).json()
            path = editor.SAVED / "Adapted" / (copy["slug"]+".json")
            self.assertTrue(path.is_file())
            self.assertFalse(list(editor.saved()))
            self.assertEqual([c["slug"] for c in editor.saved(adapted=True)], [copy["slug"]])
            self.assertEqual(self.client.post("/api/save",json=dict(copy,converted=True)).status_code,400)
            for action in ("trash","restore","trash"):
                state = self.client.post("/api/"+action,json=copy).json()
                group = "cards" if action=="restore" else "trash"
                self.assertTrue(any(c["slug"]==copy["slug"] and c["adapted"] for c in state[group]))
            self.client.post("/api/clean",json=dict(confirm=True,trashRevision=state["trashRevision"])).raise_for_status()
            self.assertFalse(path.exists())
            self.assertEqual([c["slug"] for c in editor.saved(converted=True)], [keep["slug"]])

    def test_clean_only_confirmed_trash(self):
        with TemporaryDirectory() as folder, patch.object(editor, "SAVED", Path(folder)):
            form = dict(qr=NATIVE,title="Personal",section="Other",output="Any")
            keep,remove = editor.save(form),editor.save(form)
            builtin = editor.catalog()[0]
            def post(action, **payload):
                return self.client.post("/api/"+action,json=payload)
            first = post("trash",**remove).json()
            state = post("trash",**builtin).json()
            self.assertEqual(post("clean",trashRevision=first["trashRevision"],confirm=True).status_code,400)
            self.assertEqual(post("clean",trashRevision=state["trashRevision"]).status_code,400)
            path = editor.SAVED / (remove["slug"]+".json")
            self.assertTrue(path.exists())
            self.assertEqual(post("clean",trashRevision=state["trashRevision"],confirm=True).status_code,200)
            self.assertFalse(path.exists())
            self.assertTrue((editor.SAVED/(keep["slug"]+".json")).exists())
            self.assertEqual(editor.library()["trash"],[])
            self.assertNotIn(builtin["slug"],[c["slug"] for c in editor.library()["cards"]])
            self.assertEqual(post("restore",**builtin).status_code,400)

    def test_save(self):
        with TemporaryDirectory() as d, patch.object(editor,"SAVED",Path(d)/"copies"):
            form = dict(qr=NATIVE,title="Test one",section="Rhythm",output="HD 650")
            for item in [dict(form,title=" "),dict(form,output="Any path"),
                         dict(form,qr=early_fixture()["qr"])]:
                self.assertEqual(self.client.post("/api/save",json=item).status_code,400)
            self.assertEqual(self.client.post("/api/save",json=form,headers={"origin":"https://example.org"}).status_code,403)
            self.assertFalse(editor.SAVED.exists())
            copies=[self.client.post("/api/save",json=form).json() for _ in range(2)]
            self.assertNotEqual(copies[0]["slug"], copies[1]["slug"])
            self.assertEqual(len(list(editor.saved())),2)
            self.assertTrue(all(x["qr"]==NATIVE for x in editor.saved()))

    def test_chat_popup_access(self):
        with TestClient(editor.app, base_url=editor.ORIGIN) as client:
            self.assertNotIn("tone-session", client.get("/").text)
            self.assertIn("tone-session", client.get("/chat").text)
            headers = {"origin": "null"}
            self.assertEqual(client.get("/api/library", headers=headers).status_code, 403)
            headers["X-Tone-Session"] = "invalid"
            self.assertEqual(client.post("/api/save", headers=headers).status_code, 403)
            headers["X-Tone-Session"] = editor._CHAT_KEY
            result = client.get("/api/library", headers=headers)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.headers["access-control-allow-origin"], "null")
            headers["origin"] = "https://untrusted.example"
            self.assertEqual(client.post("/api/save", headers=headers).status_code, 403)

    def test_ref(self):
        result=self.client.post("/api/ref",json={"ref":"master-of-puppets~bass38"}).json()
        self.assertEqual(unpack(result["qr"])[14],38)
        self.assertEqual(self.client.post("/api/ref",json={"ref":"missing"}).status_code,400)
        self.assertEqual(self.client.get("/api/library",headers={"host":"untrusted.example"}).status_code,403)
