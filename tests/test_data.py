import os
import tempfile
import unittest

from grr import data
from tests.helpers import WORKED, study_from


def ids(findings):
    return [f.id for f in findings]


class DataTests(unittest.TestCase):
    def test_read(self):
        study = study_from(WORKED)
        self.assertEqual(study.parts, ["P1", "P2"])
        self.assertEqual(study.operators, ["A", "B"])
        self.assertEqual(study.trials, 2)
        self.assertEqual(study.cells[("P2", "B")], [12.4, 12.6])

    def test_read_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "s.csv")
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(WORKED)
            study, _ = data.load(path)
            self.assertEqual(len(study.cells), 4)
            study, findings = data.load(os.path.join(tmp, "missing.csv"))
            self.assertIsNone(study)
            self.assertEqual(ids(findings), ["GRR001"])

    def test_column_order_free(self):
        lines = [row.split(",") for row in WORKED.strip().splitlines()]
        text = "\n".join(",".join([r[3], r[2], r[1], r[0]]) for r in lines) + "\n"
        study = study_from(text)
        self.assertEqual(study.cells, study_from(WORKED).cells)

    def test_grr001_missing_column(self):
        study, findings = data.parse("part,operator,value\nP1,A,1.0\n")
        self.assertIsNone(study)
        self.assertEqual(ids(findings), ["GRR001"])
        self.assertIn("trial", findings[0].message)
        study, findings = data.parse("")
        self.assertEqual(ids(findings), ["GRR001"])

    def test_grr002_bad_number(self):
        for bad_value in ("abc", "nan", "inf"):
            study, findings = data.parse(WORKED.replace("10.6", bad_value))
            self.assertIsNone(study)
            self.assertEqual(ids(findings), ["GRR002"])
        study, findings = data.parse(WORKED.replace("P1,A,2,10.2", "P1,A,x,10.2"))
        self.assertEqual(ids(findings), ["GRR002"])

    def test_grr003_missing_and_duplicate_trial(self):
        lines = WORKED.strip().splitlines()
        study, findings = data.parse("\n".join(lines[:-1]) + "\n")
        self.assertIsNone(study)
        self.assertIn("GRR003", ids(findings))
        dup = WORKED.replace("P1,A,2,10.2", "P1,A,1,10.2")
        study, findings = data.parse(dup)
        self.assertIsNone(study)
        self.assertTrue(any("repeats trial" in f.message for f in findings))
        blank = WORKED.replace("P1,A,2,10.2", "P1,A,2,")
        study, findings = data.parse(blank)
        self.assertEqual(ids(findings), ["GRR003"])

    def test_grr004_design_size(self):
        text = "part,operator,trial,value\n" + "".join(
            f"{p},A,{t},{10 + i + t / 10}\n" for i, p in enumerate(("P1", "P2")) for t in (1, 2))
        study, findings = data.parse(text)
        self.assertIsNone(study)
        self.assertEqual(ids(findings), ["GRR004"])
        one_part = "part,operator,trial,value\nP1,A,1,1\nP1,A,2,2\nP1,B,1,1\nP1,B,2,3\n"
        self.assertEqual(ids(data.parse(one_part)[1]), ["GRR004"])

    def test_extra_columns_ignored(self):
        lines = WORKED.strip().splitlines()
        text = "\n".join(["note," + lines[0]] + ["x," + row for row in lines[1:]]) + "\n"
        self.assertEqual(study_from(text).cells, study_from(WORKED).cells)


if __name__ == "__main__":
    unittest.main()
