import unittest

from grr import avr, constants
from tests.helpers import EQUAL_OPS, WORKED, study_from

THREE_TRIALS = """part,operator,trial,value
P1,A,1,10.0
P1,A,2,10.1
P1,A,3,10.5
P2,A,1,12.0
P2,A,2,12.0
P2,A,3,12.0
P1,B,1,10.0
P1,B,2,10.0
P1,B,3,10.0
P2,B,1,12.0
P2,B,2,12.0
P2,B,3,12.0
"""


class AvrTests(unittest.TestCase):
    def test_worked_example(self):
        res, findings = avr.compute(study_from(WORKED))
        d = res["details"]
        self.assertAlmostEqual(d["ev"], 0.17724, places=4)
        self.assertAlmostEqual(d["av"], 0.26860, places=4)
        self.assertAlmostEqual(d["grr"], 0.32181, places=4)
        self.assertAlmostEqual(d["pv"], 1.41420, places=4)
        self.assertAlmostEqual(d["tv"], 1.45035, places=4)
        self.assertAlmostEqual(res["components"]["grr"]["pct_study_var"], 22.19, places=2)
        self.assertEqual(res["ndc"], 6)
        self.assertEqual(findings, [])

    def test_worked_example_tolerance(self):
        res, _ = avr.compute(study_from(WORKED), tolerance=4.0)
        self.assertAlmostEqual(res["components"]["grr"]["pct_tolerance"], 48.27, places=2)

    def test_av_clamped(self):
        res, findings = avr.compute(study_from(EQUAL_OPS))
        self.assertEqual(res["details"]["av"], 0.0)
        self.assertIn("GRR014", [f.id for f in findings])

    def test_constants(self):
        self.assertEqual(constants.K1, {2: 0.8862, 3: 0.5908})
        self.assertEqual(constants.K2, {2: 0.7071, 3: 0.5231})
        self.assertEqual(sorted(constants.K3), list(range(2, 11)))
        self.assertEqual(constants.K3[2], 0.7071)
        self.assertEqual(constants.K3[5], 0.4030)
        self.assertEqual(constants.K3[10], 0.3146)

    def test_ucl_for_r2_and_r3(self):
        res2, _ = avr.compute(study_from(WORKED))
        self.assertAlmostEqual(res2["details"]["ucl_r"], 3.267 * 0.2, places=9)
        res3, _ = avr.compute(study_from(THREE_TRIALS))
        rbb = (0.5 + 0 + 0 + 0) / 4
        self.assertAlmostEqual(res3["details"]["r_barbar"], rbb, places=9)
        self.assertAlmostEqual(res3["details"]["ucl_r"], 2.574 * rbb, places=9)

    def test_grr010_fires(self):
        findings = avr.range_findings(study_from(THREE_TRIALS))
        self.assertEqual([f.id for f in findings], ["GRR010"])
        self.assertIn("P1/A", findings[0].message)
        self.assertEqual(avr.range_findings(study_from(WORKED)), [])

    def test_zero_noise_gives_ev_zero(self):
        text = WORKED.replace("10.2", "10.0").replace("12.2", "12.0") \
                     .replace("10.6", "10.4").replace("12.6", "12.4")
        res, _ = avr.compute(study_from(text))
        self.assertEqual(res["details"]["ev"], 0.0)

    def test_skipped_above_10_parts(self):
        rows = ["part,operator,trial,value"]
        for i in range(11):
            for op in "AB":
                for t in (1, 2):
                    rows.append(f"P{i},{op},{t},{10 + i + t / 10}")
        res, findings = avr.compute(study_from("\n".join(rows) + "\n"))
        self.assertIsNone(res)
        self.assertEqual([f.id for f in findings], ["GRR015"])


if __name__ == "__main__":
    unittest.main()
