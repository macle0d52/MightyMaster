"""Offline Mighty Master acceptance tests. No writes to the owner journal."""
import asyncio
import base64
import io
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import tone
from air import catalog, unpack
from bundle import bundle
from compare_qr import read_qr
from webui import Tools


class ToneTest(unittest.TestCase):
    def test_lookup(self):
        for song in ("Metallica Master of Puppets", "MOP", "мастер оф паппетс"):
            match, cards = tone.find(song, "metal")
            self.assertEqual(match, "exact")
            self.assertEqual([c["slug"] for c in cards], ["master-of-puppets", "local-rhythm"])
        self.assertEqual(len(tone.find("Boulevard of Broken Dreams")[1]), 2)
        self.assertEqual(len(tone.find("Green Day")[1]), 3)
        self.assertEqual(tone.find("Unknown track"), ("missing", []))
        for style in ("", "metal", "rhythm"):
            match, fallback = tone.find("Enter Sandman", style)
            self.assertEqual(match, "style_only")
            self.assertEqual(fallback[0]["slug"], "local-rhythm")
        self.assertEqual(tone.find("Enter Sandman","clean")[1][0]["slug"],"clean-soda")
        self.assertEqual(tone.find("Metallica Enter Sandman")[0], "missing")
        self.assertEqual(tone.find("Smells Like Teen Spirit")[0], "related")

    def test_song_variants(self):
        for query in ("Numb, Pink Floyd", "Pink Floyd Numb", "Comfortably Numb", "Numb"):
            result = asyncio.run(Tools().tone_lookup(query, "rock"))
            self.assertEqual(result["match"], "related" if query == "Numb" else "exact")
            self.assertEqual(set(result["show_both_refs"]), set(tone.NUMB_SOLOS))
            self.assertTrue(all(c["artist"] == "Pink Floyd" for c in result["candidates"]))
        self.assertNotIn("show_both_refs", asyncio.run(Tools().tone_lookup("Linkin Park Numb")))
        self.assertNotIn("show_both_refs", asyncio.run(Tools().tone_lookup("Master of Puppets")))

    def test_american_idiot(self):
        for query in ("American Idiot", "greenday - american idiot", "Green Day American Idiot"):
            match, cards = tone.find(query, "rock")
            self.assertEqual((match, [c["slug"] for c in cards]), ("exact", ["american-idiot"]))
        card = cards[0]
        self.assertTrue(card["variant"])
        self.assertEqual([b["model"] for b in card["blocks"] if b["on"]], ["Dual Rect", "V412"])
        expected = bytearray(unpack(tone.resolve("jk-crunchy-rock")["qr"]))
        expected[12:18] = bytes([46, 73, 42, 72, 58, 55])
        expected[26] = expected[31] = 0
        self.assertEqual(unpack(card["qr"]), expected)

    def test_all_presets(self):
        for c in catalog():
            self.assertEqual(tone.resolve(c["slug"])["qr"], c["qr"])
            self.assertIn(c["slug"], [x["slug"] for x in tone.find(c["title"])[1]])

    def test_one_byte(self):
        for key, offset in (("bass",14),("middle",15),("treble",16),("presence",17),
                            ("gain",12),("level",13),("threshold",3),("drive",9),("tone",8),
                            ("delay",30),("reverb",34)):
            tag = "boulevard-of-broken-dreams-v-2" if key in ("delay","reverb") else "local-rhythm"
            original = unpack(tone.resolve(tag)["qr"])
            variant = unpack(tone.resolve(tag+"~"+key+"13")["qr"])
            self.assertEqual([i for i in range(42) if original[i]!=variant[i]], [offset])
        test = tone.resolve("local-rhythm~bass38~middle40")
        self.assertEqual(unpack(test["qr"])[14:16],bytes([38,40]))
        self.assertEqual(unpack(tone.resolve("local-rhythm")["qr"])[14],44)

    def test_errors(self):
        for bad in ("../../", "local-rhythm~bass101", "local-rhythm~bass-1", "local-rhythm~bass44",
                    "master-of-puppets~threshold38", "mesa-jz~bass34", "local-rhythm~delay40",
                    "local-rhythm~volume5", "local-rhythm~bass20" + "~bass25~bass50"*5):
            with self.assertRaises(ValueError):
                tone.resolve(bad)

    def test_editor_links(self):
        ref = "american-idiot~bass38"
        doc, info = tone.card_result(ref, "hd650")
        self.assertNotIn("editor_links", info)
        url = "http://127.0.0.1:8769/chat?ref=" + ref
        body = doc.body.decode()
        self.assertEqual(body.count(url), 3)
        self.assertIn(url + "&amp;action=compare", body)
        self.assertIn(url + "&amp;action=save&amp;output=hd650", body)
        early = next(c for c in catalog() if c["header"][1] == 1)
        self.assertNotIn(b"action=", tone.card_result(early["slug"])[0].body)

    def test_embed(self):
        doc, info = asyncio.run(Tools().tone_adjust("local-rhythm","bass",38,"speakers"))
        self.assertIn(b'iframe:height', doc.body)
        self.assertIn(b'ResizeObserver', doc.body)
        png = re.search('base64,([^"]+)',doc.body.decode())[1]
        self.assertEqual(read_qr(io.BytesIO(base64.b64decode(png))),tone.resolve(info["ref"])["qr"])
        self.assertEqual(info["active"]["AMP"]["Bass"],38)
        self.assertNotIn("base64",str(info))
        self.assertEqual(tone.explain("T Screamer")["slot"],tone.explain("компрессор")["slot"])

    def test_log(self):
        ref = "local-rhythm~bass38"
        def record(text,output="speakers",score=4):
            return asyncio.run(Tools().tone_save(ref,output,"бас ровнее","rhythm","bridge",score,
                                                 [{"role":"user","content":text}],{}))
        with tempfile.TemporaryDirectory() as folder, patch.object(tone,"DATA",Path(folder)):
            for msg in ("бас ровнее", "Не сохраняй, бас ровнее", "Запиши другую фразу 4/5",
                        "Сохрани бас ровнее", "Сохрани наушники, бас ровнее 4/5"):
                self.assertIn("error",record(msg))
            self.assertFalse(list(Path(folder).rglob("*.json")))
            msg = "Запиши отзыв, динамики, бас ровнее, 4/5"
            self.assertEqual(record(msg)["status"],"saved")
            self.assertEqual(record(msg)["status"],"already_saved")
            self.assertEqual(len(tone.notes(ref,"speakers")),1)
            self.assertFalse(tone.notes(ref,"hd650"))
            self.assertFalse(tone.notes("local-rhythm","speakers"))
            self.assertIn("error",record(msg,"../bad"))

    def test_bundle(self):
        namespace = {}
        exec(bundle(), namespace)
        self.assertEqual(namespace["DATA"],tone.DATA)
        self.assertEqual(namespace["resolve"]("local-rhythm~bass38"),tone.resolve("local-rhythm~bass38"))

    def test_english_ui_and_bilingual_input(self):
        for topic in ("компрессор", "T Screamer", "гейт", *tone.GUIDE):
            guide = tone.explain(topic)
            self.assertNotRegex(guide["advice"], "[а-яА-ЯёЁ]")
        for ref in ("master-of-puppets", "local-rhythm~bass38", "mesa-jz"):
            doc, _ = tone.card_result(ref, "speakers")
            self.assertIn('lang="en"', doc.body.decode())
            self.assertNotRegex(doc.body.decode(), "[а-яА-ЯёЁ]")
        with tempfile.TemporaryDirectory() as folder, patch.object(tone, "DATA", Path(folder)):
            for msg, note in (("Please save my speaker feedback, tighter bass, 4 out of 5", "tighter bass"),
                              ("Запиши отзыв, динамики, бас плотнее, 4 из 5", "бас плотнее")):
                result = asyncio.run(Tools().tone_save("local-rhythm", "speakers", note, rating=4,
                    __messages__=[{"role":"user", "content":msg}]))
                self.assertEqual(result["status"], "saved")
                self.assertNotRegex(str(result), "[а-яА-ЯёЁ]")
            self.assertEqual({n["note"] for n in tone.notes("local-rhythm", "speakers")},
                             {"tighter bass", "бас плотнее"})
