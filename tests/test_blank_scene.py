import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from blank_scene import BlankSceneDocument
from stagemix import SceneDocument


class BlankSceneDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = BlankSceneDocument.create()

    def test_scene_has_requested_inventory(self):
        lines = self.doc.lines
        self.assertEqual(sum(x.startswith("/ch/") and "/config " in x for x in lines), 32)
        self.assertEqual(sum(x.startswith("/bus/") and "/config " in x for x in lines), 16)
        self.assertEqual(sum(x.startswith("/mtx/") and "/config " in x for x in lines), 6)
        self.assertIn('/main/st/config "" 66 WH', lines)
        self.assertIn('/ch/01/mix/01 OFF -oo +0 EQ-> 0', lines)
        self.assertIn('/ch/01/mix/09 OFF -oo +0 POST 0', lines)

    def test_main_lr_has_active_flat_stereo_geq_insert(self):
        lines = self.doc.lines
        self.assertIn("/main/st/insert ON PRE FX5L", lines)
        self.assertIn("/fx/5 GEQ", lines)
        par = next(x for x in lines if x.startswith("/fx/5/par ")).split()[1:]
        self.assertEqual(len(par), 64)
        self.assertTrue(all(float(v) == 0.0 for v in par))
        self.doc.set_main_geq_band(7, 3.5)
        updated = next(x for x in self.doc.lines if x.startswith("/fx/5/par ")).split()[1:]
        self.assertEqual(float(updated[6]), 3.5)
        self.doc.set_main_geq_band(7, 0.0)

    def test_matrix_has_no_insert_geq(self):
        lines = self.doc.lines
        inserts = [x for x in lines if x.startswith("/mtx/") and "/insert " in x]
        self.assertEqual(len(inserts), 6)
        self.assertFalse(any("FX" in x for x in inserts))

    def test_all_eq_gains_are_zero(self):
        for line in self.doc.lines:
            if "/eq/" in line:
                self.assertEqual(float(line.split()[3]), 0.0)

    def test_scene_reader_accepts_generated_scoped_scn(self):
        parsed = SceneDocument(self.doc.data)
        self.assertEqual(len(parsed.channels()), 32)
        self.assertEqual(parsed.channel(1)["name"], "")

    def test_validation_and_file_roundtrip(self):
        self.assertEqual(self.doc.validate(), [])
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "STAGEMIX_BLANK.scn"
            size = self.doc.save_verified(str(path))
            self.assertEqual(path.stat().st_size, size)
            self.assertEqual(path.read_bytes(), self.doc.data)


if __name__ == "__main__":
    unittest.main()
