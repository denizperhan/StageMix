import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import unittest
from blank_session import BlankSession


class BlankSessionTests(unittest.TestCase):
    def test_starts_without_scene_file_and_selects_ch1(self):
        session = BlankSession()
        self.assertEqual((session.selected_section, session.selected_number), ("inputs", 1))
        self.assertEqual(len(session.channels), 55)

    def test_main_lr_geq_starts_flat_and_can_reset(self):
        session = BlankSession()
        self.assertEqual(session.geq_main_lr, [0.0] * 31)
        session.set_main_geq_band(16, 4.5)
        self.assertEqual(session.geq_main_lr[15], 4.5)
        session.reset_main_geq()
        self.assertEqual(session.geq_main_lr, [0.0] * 31)

    def test_selection_and_gain_ranges(self):
        session = BlankSession()
        session.select("matrices", 6)
        self.assertEqual((session.selected_section, session.selected_number), ("matrices", 6))
        with self.assertRaises(ValueError):
            session.select("matrices", 7)
        with self.assertRaises(ValueError):
            session.set_main_geq_band(32, 0)
        with self.assertRaises(ValueError):
            session.set_main_geq_band(1, 20)


if __name__ == "__main__":
    unittest.main()
