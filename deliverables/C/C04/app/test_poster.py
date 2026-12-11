import unittest
import energy


class Poster(unittest.TestCase):
    def test_reference(self):
        self.assertTrue(energy.factors_ok())
        s = energy.compare(60, 40.2, 39734, "FeCl3")
        self.assertEqual(round(s["annual_cost_delta_krw"]/1e8, 2), 2.27)
        for field, expected in (("d_c", [227, 277]), ("annual_t", [83, 101]), ("households", [59, 72])):
            self.assertEqual([round(x[field]) for x in s["routes"]], expected)
        self.assertIsNone(s["total"])

    def test_scope(self):
        self.assertFalse(energy.compare(60, 40, 100, "PAC")["routes"])
        for dose in (20, 40, 60):
            s = energy.compare(dose, 40, 100, "FeCl3")
            for x in s["routes"]:
                self.assertTrue(x["fid"].startswith("P03_"))
                self.assertAlmostEqual(x["d_c"], (dose-40)*0.1*x["ef"])
        self.assertAlmostEqual(energy.compare(60, 40.2, 10000, "FeCl3", historical=True)["routes"][0]["d_c"], 66.687192)
