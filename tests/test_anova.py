import unittest

from grr import anova, report
from tests.helpers import EQUAL_OPS, WORKED, sample, study_from


class AnovaTests(unittest.TestCase):
    def test_worked_example(self):
        res, findings = anova.compute(study_from(WORKED))
        d = res["details"]
        self.assertAlmostEqual(d["ss"]["part"], 8.0, places=9)
        self.assertAlmostEqual(d["ss"]["operator"], 0.32, places=9)
        self.assertAlmostEqual(d["ss"]["part_operator"], 0.0, places=9)
        self.assertAlmostEqual(d["ss"]["error"], 0.08, places=9)
        self.assertTrue(d["pooled"])
        c = res["components"]
        self.assertAlmostEqual(c["rep"]["variance"], 0.016, places=9)
        self.assertAlmostEqual(c["op"]["variance"], 0.076, places=9)
        self.assertAlmostEqual(c["part"]["variance"], 1.996, places=9)
        self.assertAlmostEqual(c["grr"]["variance"], 0.092, places=9)
        self.assertAlmostEqual(c["grr"]["pct_study_var"], 20.99, places=2)
        self.assertEqual(res["ndc"], 6)
        self.assertIn("GRR013", [f.id for f in findings])

    def test_ss_sum_to_total(self):
        for study in (study_from(WORKED), sample("good.csv"), sample("interaction.csv")):
            ss = anova.compute(study)[0]["details"]["ss"]
            parts = ss["part"] + ss["operator"] + ss["part_operator"] + ss["error"]
            self.assertAlmostEqual(parts, ss["total"], delta=1e-9 * ss["total"])

    def test_pooled_and_not_pooled(self):
        pooled, _ = anova.compute(sample("good.csv"))
        self.assertTrue(pooled["details"]["pooled"])
        self.assertEqual(pooled["components"]["po"]["variance"], 0.0)
        unpooled, findings = anova.compute(sample("interaction.csv"))
        self.assertFalse(unpooled["details"]["pooled"])
        self.assertGreater(unpooled["components"]["po"]["variance"], 0.0)
        self.assertNotIn("GRR013", [f.id for f in findings])

    def test_negative_component_clamped(self):
        res, findings = anova.compute(study_from(EQUAL_OPS))
        self.assertEqual(res["components"]["op"]["variance"], 0.0)
        self.assertIn("GRR014", [f.id for f in findings])

    def test_interaction_significant(self):
        res, _ = anova.compute(sample("interaction.csv"))
        self.assertLess(res["details"]["p_po"], 0.05)

    def test_alpha_extremes(self):
        # Pooled when p >= alpha, so alpha 0 always pools and alpha 1 does not pool here.
        always, _ = anova.compute(sample("interaction.csv"), alpha=0.0)
        self.assertTrue(always["details"]["pooled"])
        never, _ = anova.compute(sample("good.csv"), alpha=1.0)
        self.assertFalse(never["details"]["pooled"])

    def test_ndc_floor_and_minimum(self):
        res, _ = report.build("t", 1.0, 0.0, 9.0)
        self.assertEqual(res["ndc"], 4)  # floor(1.41 * 3 / 1) = 4
        res, _ = report.build("t", 1.0, 0.0, 0.01)
        self.assertEqual(res["ndc"], 1)  # minimum 1
        res, _ = report.build("t", 0.0, 0.0, 1.0)
        self.assertIsNone(res["ndc"])  # infinite

    def test_methods_agree_on_good(self):
        from grr import avr
        study = sample("good.csv")
        a = avr.compute(study)[0]["components"]["grr"]["std_dev"]
        b = anova.compute(study)[0]["components"]["grr"]["std_dev"]
        self.assertLess(abs(a - b) / b, 0.25)


if __name__ == "__main__":
    unittest.main()
