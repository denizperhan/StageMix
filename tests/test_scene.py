import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from stagemix import SceneDocument


def make_scene() -> bytes:
    lines = ['#4.0# "Synthetic test scene" "" %000000000 1\n']
    lines.extend(
        f'/ch/{number:02d}/config "CHANNEL {number:02d}" 1 CYi {number}\n'
        for number in range(1, 33)
    )
    lines.extend([
        "/ch/01/preamp 0.0 OFF 0.0\n",
        "/ch/01/gate OFF\n",
        "/ch/01/dyn OFF\n",
        "/ch/01/eq OFF\n",
        "/ch/01/eq/1 100.0 0.0 1.0\n",
        "/ch/01/mix/01 0.0 ON\n",
        "/unknown/vendor/command KEEP THIS EXACTLY\n",
    ])
    return "".join(lines).encode("utf-8")


class SceneTests(unittest.TestCase):
    def test_read_and_lossless_roundtrip(self):
        raw = make_scene()
        document = SceneDocument(raw)
        self.assertEqual(len(document.channels()), 32)
        self.assertEqual(document.data, raw)
        self.assertIn("/unknown/vendor/command KEEP THIS EXACTLY", document.text)

    def test_rename_only_target_channel(self):
        raw = make_scene()
        document = SceneDocument(raw)
        document.rename(1, "KICK NEW")
        self.assertEqual(document.channel(1)["name"], "KICK NEW")
        self.assertEqual(document.channel(2)["name"], "CHANNEL 02")
        before = raw.decode("utf-8").splitlines()
        after = document.data.decode("utf-8").splitlines()
        self.assertEqual(sum(left != right for left, right in zip(before, after)), 1)
        self.assertEqual(document.validate(), [])
        self.assertIn("/unknown/vendor/command KEEP THIS EXACTLY", document.text)

    def test_save_and_reread(self):
        document = SceneDocument(make_scene())
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "roundtrip.scn"
            written = document.save_verified(str(target))
            self.assertEqual(target.read_bytes(), make_scene())
            self.assertEqual(written, len(make_scene()))

    def test_rejects_non_scene(self):
        with self.assertRaises(ValueError):
            SceneDocument(b"not a scene\n")


if __name__ == "__main__":
    unittest.main()
