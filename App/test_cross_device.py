"""Strict and interactive Pro/Space conversion tests."""
import base64
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import air
import cross_device as cd
import editor
from test_native_qr import NATIVE


class ConversionTest(unittest.TestCase):
    def setUp(self):
        self.p = bytearray(113)
        self.p[1:10] = bytes([65, 65, 13, 65, 1, 65, 65, 68, 7])
        self.p[27:33] = bytes([90, 35, 45, 55, 60, 70])
        self.p[78:81] = bytes([58, 0, 100])
        self.p[89:98] = bytes(cd.ORDER)

    def qr(self):
        return air.PREFIX + base64.b64encode(bytes([15,1])+self.p).decode()

    def convert(self):
        return editor.validate(cd.convert_pro(self.qr()))

    def test_parameter_positions_and_level(self):
        self.p[2] = 7
        self.p[20:23] = bytes([35,75,50])
        self.p[8] = 4
        self.p[70:72] = bytes([36,10])
        self.p[84] = 100
        d = self.convert()
        self.assertEqual(list(d[:2]), [11,2])
        self.assertEqual(list(d[5:10]), [127,11,35,50,75])
        self.assertEqual(list(d[11:14]), [5,90,35])
        self.assertEqual(list(d[19:21]), [4,66])
        self.assertEqual(list(d[31:35]), [127,3,36,10])
        self.p[84] = 0
        self.assertEqual(self.convert(),d)

    def test_switch_and_delay_scale(self):
        self.p[3],self.p[32] = 1,1
        self.p[7] = 2
        self.p[61:64] = bytes([34,55,100])
        d = self.convert()
        self.assertEqual(d[17],127)
        self.assertEqual(list(d[27:31]),[1,89,55,34])

    def test_reject_lossy_and_invalid(self):
        for changes in ({4:1},{1:1,2:7},{9:36},{9:71},{3:10},{78:24},{79:1},
                        {89:3,92:5},{89:0},{3:128},{7:4},{8:2},{27:101}):
            old = self.p.copy()
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                for offset,value in changes.items():
                    self.p[offset] = value
                self.convert()
            self.p = old

    def test_pro_is_not_a_native_air_payload(self):
        with self.assertRaises(ValueError):
            air.unpack(self.qr())
        with self.assertRaises(ValueError):
            cd.convert_pro(self.qr()[:-4])

    def test_optional_label_does_not_change_tone(self):
        expected = self.convert()
        for label in (b"Prog_Ambient_Cl", b"Test - Clean"):
            self.p[98:] = label.ljust(15, b"\0")
            self.assertEqual(self.convert(), expected)
            self.assertEqual(editor.validate(cd.conversion_plan(self.qr())["qr"]), expected)
        for label in (b"X\0Y", b"\xff", b"X\n"):
            self.p[98:] = label.ljust(15, b"\0")
            with self.assertRaises(ValueError):
                cd.conversion_plan(self.qr())

    def test_partial_models_only_in_review(self):
        self.p[6], self.p[8] = 9, 2
        self.p[54:58] = bytes([11,22,1,33])
        self.p[70:74] = bytes([44,55,66,77])
        with self.assertRaises(ValueError):
            self.convert()
        plan = cd.conversion_plan(self.qr())
        d = editor.validate(plan["qr"])
        self.assertEqual(list(d[21:26]), [127,3,11,22,33])
        self.assertEqual(list(d[31:36]), [127,1,44,77,50])
        for warning in ("Mode", "Pre Delay", "Liveliness"):
            self.assertIn(warning, str(plan["warnings"]))

    def test_slot_conflict_order_and_omissions(self):
        self.p[1], self.p[2], self.p[4], self.p[7] = 1, 5, 1, 4
        self.p[89], self.p[92] = 3, 5
        self.p[78:81] = bytes([80,1,99])
        plan = cd.conversion_plan(self.qr())
        for warning in ("Rose Comp omitted", "EQ", "Tape Echo omitted", "order", "cuts", "gain limited"):
            self.assertIn(warning, str(plan["warnings"]))
        self.assertEqual(plan["target"], ["Noise Gate","T Screamer",air.AMPS[5],air.CABS[4]])
        self.assertEqual(editor.validate(plan["qr"])[20], 100)
        self.p[2] = 14
        self.assertIn("Rose Comp", cd.conversion_plan(self.qr())["target"])

    def test_trials_require_consent_and_allow_other_choices(self):
        self.p[3], self.p[9] = 14, 13
        plan = cd.conversion_plan(self.qr())
        self.assertNotIn("qr", plan)
        with self.assertRaises(ValueError):
            self.convert()
        suggested = plan["suggestions"]
        self.assertEqual(suggested["amp"]["name"], "Fireman HBE")
        self.assertEqual(suggested["cab"]["name"], "V412")
        choices = {key:item["index"] for key,item in suggested.items()}
        result = editor.validate(cd.conversion_plan(self.qr(), choices)["qr"])
        self.assertEqual((result[11],result[13],result[19]), (6,20,7))
        other = editor.validate(cd.conversion_plan(self.qr(), dict(amp=0,cab=0))["qr"])
        self.assertEqual((other[11],other[19]), (0,0))

    def test_no_inference_for_user_ir_or_bypass(self):
        self.assertEqual(cd.conversion_plan(self.qr())["suggestions"], {})
        for cab in (35, 54, 64+13):
            self.p[9] = cab
            plan = cd.conversion_plan(self.qr())
            self.assertEqual(plan["suggestions"], {})
            self.assertNotIn("qr", plan)
            self.assertIn("by ear", str(plan["warnings"]))

    def test_bypass_and_output_range(self):
        self.p[3] |= 64
        self.p[9] |= 64
        preview = cd.conversion_plan(self.qr())
        self.assertNotIn("qr", preview)
        self.assertTrue(all("bypassed" in s for s in preview["required"].values()))
        self.p[84] = 101
        with self.assertRaises(ValueError):
            cd.conversion_plan(self.qr())

    def test_import_and_explicit_replacements(self):
        self.p[3], self.p[9] = 10, 36
        with (TestClient(editor.app, base_url=editor.ORIGIN,
                         headers={"origin":editor.ORIGIN,"X-Tone-Editor":"1"}) as client,
              patch.object(editor,"read_payload",return_value=self.qr()) as read,
              patch.object(editor,"save") as save):
            plan = client.post("/api/import",content=b"image").json()["conversion"]
            self.assertEqual(set(plan["required"]), {"amp","cab"})
            self.assertNotIn("qr", plan)
            def convert(choices):
                return client.post("/api/convert",json={"source":self.qr(),"choices":choices})
            for choices in (None, {}, {"amp":1}, {"amp":True,"cab":0}, {"amp":0,"cab":-1},
                            {"amp":0,"cab":99}, {"amp":0,"cab":0,"mod":0}):
                self.assertEqual(convert(choices).status_code, 400)
            d = editor.validate(convert({"amp":0,"cab":2}).json()["conversion"]["qr"])
            self.assertEqual((d[11],d[13],d[19]), (0,20,2))
            read.return_value = NATIVE
            self.assertEqual(client.post("/api/import",content=b"image").json(), {"qr":NATIVE})
            save.assert_not_called()
