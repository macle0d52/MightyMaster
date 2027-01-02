"""Offline catalog and preset reference tests."""
import hashlib
import unittest
from unittest.mock import patch

import tone
from air import catalog, unpack
from test_native_qr import early_fixture


class PresetReferenceTest(unittest.TestCase):
    def test_community_catalog(self):
        self.assertEqual(len(catalog()), 77)
        self.assertFalse(any(c["variant"] for c in catalog()))
        for slug in ("american-idiot", "local-rhythm"):
            with self.assertRaises(ValueError):
                tone.resolve(slug)

    def test_shared_catalog_payload(self):
        groups = {}
        for card in catalog():
            groups.setdefault(unpack(card["qr"]), set()).add(card["slug"])
        duplicates = [slugs for slugs in groups.values() if len(slugs) > 1]
        self.assertEqual(duplicates, [{"default-preset-5", "blues"}])

    def test_plug_additions_and_source_matches(self):
        codes = {c["slug"]: unpack(c["qr"]) for c in catalog()}
        added = {
            "aidamos-clean-bass-vintage", "megadeth", "system-of-a-down",
            "black-sabbath-2", "between-the-buried-and-me", "ac-dc-sound",
            "1-my-clean-clapton", "3-woody", "metallica-form-whom-the-bell-tolls",
            "jm-slow-dancing", "sweet-child-o-mine-intro-and-solo",
        }
        new = {bytes(codes[k]) for k in added}
        self.assertEqual(len(new), 11)
        self.assertTrue(new.isdisjoint(bytes(codes[k]) for k in codes.keys() - added))
        self.assertTrue(all(q[1] == 2 for q in codes.values()))
        for slug, digest in (("chris-isaac-wicked-game", "0cd4b5ade19e4c0d"),
                             ("rockman-man", "390fe8fc1055a5ff")):
            self.assertEqual(hashlib.sha256(codes[slug]).hexdigest()[:16], digest)

    def test_all_presets(self):
        for c in catalog():
            self.assertEqual(tone.resolve(c["slug"])["qr"], c["qr"])

    def test_one_byte(self):
        for key, offset in (("bass",14),("middle",15),("treble",16),("presence",17),
                            ("gain",12),("level",13),("threshold",3),("drive",9),("tone",8),
                            ("delay",30),("reverb",34)):
            tag = "boulevard-of-broken-dreams-v-2" if key in ("delay","reverb") else "master-of-puppets"
            if key == "threshold":
                tag = "boulevard-of-broken-dreams-v-2"
            original = unpack(tone.resolve(tag)["qr"])
            variant = unpack(tone.resolve(tag+"~"+key+"13")["qr"])
            self.assertEqual([i for i in range(42) if original[i]!=variant[i]], [offset])
        test = tone.resolve("master-of-puppets~bass38~middle40")
        self.assertEqual(unpack(test["qr"])[14:16],bytes([38,40]))
        self.assertEqual(unpack(tone.resolve("master-of-puppets")["qr"])[14],75)

    def test_errors(self):
        for bad in ("../../", "master-of-puppets~bass101", "master-of-puppets~bass-1", "master-of-puppets~bass75",
                    "master-of-puppets~threshold38", "master-of-puppets~delay40",
                    "master-of-puppets~volume5", "master-of-puppets~bass20" + "~bass25~bass50"*5):
            with self.assertRaises(ValueError):
                tone.resolve(bad)

    def test_external_early_qr_is_still_read_only(self):
        with patch.object(tone, "catalog", return_value=[early_fixture()]):
            with self.assertRaises(ValueError):
                tone.resolve("mesa-jz~bass34")
