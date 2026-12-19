import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from stagemix_visual import SceneDocument, parse_freq, format_freq, compressor_output, _response


def sample():
    rows=['#4.0# "Synthetic scene" "" %000000000 1\n']
    for n in range(1,33):
        rows += [
            f'/ch/{n:02d}/config "CH {n:02d}" 1 CYi {n}\n',
            f'/ch/{n:02d}/preamp +0.0 OFF OFF 24  32\n',
            f'/ch/{n:02d}/dyn ON COMP PEAK LOG -14.0 4.0 1 0.00 10 10.0  151 POST 0 100 OFF\n',
            f'/ch/{n:02d}/eq ON\n',
            f'/ch/{n:02d}/eq/1 PEQ 133.7 +0.00 2.0\n',
            f'/ch/{n:02d}/eq/2 PEQ 496.6 +0.00 2.0\n',
            f'/ch/{n:02d}/eq/3 PEQ 1k97 +0.00 2.0\n',
            f'/ch/{n:02d}/eq/4 HShv 10k02 +0.00 2.0\n',
        ]
    rows.append('/unknown/preserved EXACTLY\n')
    return ''.join(rows).encode()


class VisualProcessingTests(unittest.TestCase):
    def setUp(self):
        self.doc=SceneDocument(sample())

    def test_x32_frequency_encoding(self):
        self.assertEqual(parse_freq("1k97"),1970)
        self.assertEqual(parse_freq("10k02"),10020)
        self.assertEqual(format_freq(1970),"1k97")
        self.assertEqual(format_freq(10020),"10k02")

    def test_four_band_eq_edit_preserves_unrelated_lines(self):
        before=self.doc.raw("/ch/01/eq/3")
        self.doc.set_eq_band(1,2,"PEQ",250,-3.5,1.8)
        band=self.doc.eq_band(1,2)
        self.assertEqual((band["frequency"],band["gain"],band["q"]),(250,-3.5,1.8))
        self.assertEqual(self.doc.raw("/ch/01/eq/3"),before)
        self.assertIn("/unknown/preserved EXACTLY",self.doc.text)

    def test_hpf_edit(self):
        self.doc.set_hpf(1,True,100)
        self.assertTrue(self.doc.preamp(1)["hpf"])
        self.assertEqual(self.doc.preamp(1)["frequency"],100)

    def test_compressor_read_write(self):
        current=self.doc.dynamics(1)
        self.assertEqual(current["threshold"],-14)
        self.assertEqual(current["ratio"],4)
        self.doc.set_dynamics(1,{"enabled":True,"mode":"COMP","detector":"RMS","envelope":"LOG",
            "threshold":-18,"ratio":3,"knee":2,"makeup":1.5,"attack":25,"hold":20,"release":180})
        updated=self.doc.dynamics(1)
        self.assertEqual(updated["threshold"],-18)
        self.assertEqual(updated["ratio"],3)
        self.assertEqual(updated["detector"],"RMS")
        self.assertTrue(self.doc.raw("/ch/01/dyn").endswith("POST 0 100 OFF"))

    def test_static_transfer_curve_and_eq_response(self):
        self.assertEqual(compressor_output(-30,-20,4,0),-30)
        self.assertAlmostEqual(compressor_output(-12,-20,4,0),-18)
        self.assertAlmostEqual(_response("PEQ",1000,6,1,1000),6,places=3)

if __name__=="__main__":
    unittest.main()
