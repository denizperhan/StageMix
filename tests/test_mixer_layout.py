import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import unittest
from mixer_layout import (
    INPUTS, BUSES, MATRICES, MAIN_LR, SECTIONS,
    channel_address, inventory, neutral_geq31,
)


class MixerLayoutTests(unittest.TestCase):
    def test_requested_section_counts(self):
        self.assertEqual([(s.key, s.count, s.eq_bands) for s in SECTIONS], [
            ("inputs", 32, 4), ("buses", 16, 6),
            ("matrices", 6, 6), ("main_lr", 1, 6),
        ])
        self.assertEqual(len(inventory()), 55)

    def test_addresses(self):
        self.assertEqual(channel_address(INPUTS, 1), "/ch/01")
        self.assertEqual(channel_address(BUSES, 16), "/bus/16")
        self.assertEqual(channel_address(MATRICES, 6), "/mtx/06")
        self.assertEqual(channel_address(MAIN_LR, 1), "/main/st")

    def test_geq_is_31_flat_bands(self):
        gains = neutral_geq31()
        self.assertEqual(len(gains), 31)
        self.assertTrue(all(value == 0.0 for value in gains))

    def test_invalid_number_rejected(self):
        with self.assertRaises(ValueError):
            channel_address(INPUTS, 33)
        with self.assertRaises(ValueError):
            channel_address(MAIN_LR, 2)


if __name__ == "__main__":
    unittest.main()
