"""Read-only equipment guide integrity checks."""
import unittest
from fastapi.testclient import TestClient
import editor


class GearTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(editor.app,base_url=editor.ORIGIN))
        self.info = self.client.get("/api/gear").json()

    def test_complete_guide(self):
        rows = self.info["entries"]
        self.assertEqual(len(rows),61)
        self.assertEqual(len({(e["slot"],e["name"]) for e in rows}),61)
        self.assertEqual(sum(len(e["knobs"]) for e in rows),172)
        self.assertNotIn("photos",self.info)
        self.assertEqual(self.client.get("/gear/photo/katana").status_code,404)
        for e in rows:
            self.assertTrue(all(e[k] for k in ("name","ref","sound","use","tip","knobs")))
            for name in e["pair"].split(" + "):
                self.assertTrue(any(other["name"]==name and other["slot"]!=e["slot"] for other in rows),name)
        self.assertEqual(next(e["ref"] for e in rows if e["name"]=="Dual Rect"),"Mesa/Boogie Dual Rectifier")
