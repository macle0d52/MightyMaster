"""Mightier Amp export on Mighty Air firmware 2.3.1, captured 2026-12-27."""
import base64
import io
import unittest

from air import catalog, decode, unpack
from build import render
from compare_qr import read_qr


NATIVE = "nux://MightyAmp:CwIAKS9/BVVUCn8HUFpLCVczfwQwAAEyPCgAAB4KFQABChcqAAAAAAAA"


def early_fixture():
    """Recreate the original 06 01 header for legacy import checks."""
    card = next(c for c in catalog() if c["slug"] == "mesa-jz")
    raw = bytes([6, 1]) + unpack(card["qr"])[2:]
    qr = "nux://MightyAmp:" + base64.b64encode(raw).decode("ascii")
    return dict(card, qr=qr, header=[6, 1])


class NativeExportTest(unittest.TestCase):
    def test_master_of_puppets(self):
        reference = next(c for c in catalog() if c["slug"] == "master-of-puppets")
        source, native = unpack(reference["qr"]), unpack(NATIVE)
        self.assertEqual(len(native), 42)
        self.assertEqual({i: (a, b) for i, (a, b) in enumerate(zip(source, native)) if a != b},
                         {0: (6, 11), 3: (39, 41), 4: (83, 47), 5: (1, 127),
                          10: (0, 127), 18: (0, 127)})
        blocks = decode(NATIVE)
        self.assertFalse(blocks[0]["on"])
        self.assertEqual(blocks[0]["params"], {"Threshold": 41, "Sustain": 47})
        self.assertEqual(blocks[1:], reference["blocks"][1:])
        self.assertEqual(blocks[2]["params"]["Level"], 90)
        self.assertEqual(blocks[2]["params"]["Bass"], 75)

    def test_round_trip(self):
        png = base64.b64decode(render(NATIVE).split(",", 1)[1])
        self.assertEqual(read_qr(io.BytesIO(png)), NATIVE)
