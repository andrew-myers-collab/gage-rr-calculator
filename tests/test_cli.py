import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from grr import cli, report
from tests.helpers import SAMPLES


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main([str(a) for a in argv])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def sample_run(name, *extra):
    return run("study", SAMPLES / name, "--format", "json", *extra)


class ResultTests(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(report.classify(9.99, 10), "acceptable")
        self.assertEqual(report.classify(10.0, 10), "marginal")
        self.assertEqual(report.classify(30.0, 10), "marginal")
        self.assertEqual(report.classify(30.01, 10), "not acceptable")

    def test_low_ndc_lowers_acceptable(self):
        self.assertEqual(report.classify(5.0, 4), "marginal")
        self.assertEqual(report.classify(5.0, 5), "acceptable")
        self.assertEqual(report.classify(5.0, None), "acceptable")
        self.assertEqual(report.classify(40.0, 2), "not acceptable")

    def test_tolerance_uses_larger_percent(self):
        _, out, _ = sample_run("good.csv")
        plain = json.loads(out)["methods"]["anova"]
        self.assertEqual(plain["result"], "acceptable")
        _, out, _ = sample_run("good.csv", "--tolerance", "0.5")
        tol = json.loads(out)["methods"]["anova"]
        self.assertGreater(tol["components"]["grr"]["pct_tolerance"],
                           tol["components"]["grr"]["pct_study_var"])
        self.assertEqual(tol["grr_pct"], tol["components"]["grr"]["pct_tolerance"])
        self.assertNotEqual(tol["result"], "acceptable")


class CliTests(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(run("study", SAMPLES / "good.csv")[0], 0)
        self.assertEqual(run("study", SAMPLES / "marginal.csv")[0], 1)
        code, _, err = run("study", SAMPLES / "unbalanced.csv")
        self.assertEqual(code, 2)
        self.assertIn("GRR003", err)
        self.assertEqual(run("check", SAMPLES / "unbalanced.csv")[0], 2)
        self.assertEqual(run("check", SAMPLES / "good.csv")[0], 0)

    def test_json_sorted_and_parses(self):
        code, out, _ = sample_run("marginal.csv")
        doc = json.loads(out)
        self.assertEqual(out.strip(), json.dumps(doc, sort_keys=True, indent=2))
        self.assertEqual(doc["design"], {"operators": 3, "parts": 10, "trials": 3})
        self.assertEqual(sorted(doc["methods"]), ["anova", "avr"])
        self.assertEqual(sorted(doc["findings"][0]), ["id", "message", "severity"])

    def test_json_infinite_ndc_is_null(self):
        res, _ = report.build("t", 0.0, 0.0, 1.0)
        self.assertIsNone(json.loads(report.dump_json(res))["ndc"])

    def test_constants_command(self):
        code, out, _ = run("constants")
        self.assertEqual(code, 0)
        for text in ("K1", "K2", "K3", "D4", "0.8862", "0.5231", "0.3146", "3.267", "2.574"):
            self.assertIn(text, out)

    def test_text_output_form(self):
        code, out, _ = run("study", SAMPLES / "marginal.csv")
        self.assertEqual(code, 1)
        for text in ("method: avr", "method: anova", "Repeatability (EV)", "Part x Operator",
                     "ndc:", "findings:", "result: avr marginal, anova marginal"):
            self.assertIn(text, out)
        self.assertNotIn("%tolerance", out)

    def test_demo_with_tolerance(self):
        # 6 x sigma_GRR / 2.0 is about 42 %, so the tolerance rule gives "not acceptable".
        code, out, _ = run("study", SAMPLES / "marginal.csv", "--tolerance", "2.0")
        self.assertEqual(code, 1)
        self.assertIn("%tolerance", out)
        self.assertIn("result: avr not acceptable, anova not acceptable", out)
        code, out, _ = run("study", SAMPLES / "marginal.csv", "--tolerance", "6.0")
        self.assertIn("result: avr marginal, anova marginal", out)

    def test_method_and_input_options(self):
        code, out, _ = run("study", SAMPLES / "good.csv", "--method", "anova")
        self.assertNotIn("method: avr", out)
        self.assertEqual(run("study", SAMPLES / "good.csv", "--tolerance", "0")[0], 2)
        self.assertEqual(run("study", SAMPLES / "nope.csv")[0], 2)

    def test_avr_only_with_many_parts_is_an_error(self):
        rows = ["part,operator,trial,value"]
        for i in range(11):
            for op in "AB":
                for t in (1, 2):
                    rows.append(f"P{i},{op},{t},{10 + i * 1.7 + t / 10 + (op == 'B') / 10}")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.csv"
            path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
            code, out, _ = run("study", path, "--format", "json")
            self.assertIn(code, (0, 1))
            self.assertEqual(list(json.loads(out)["methods"]), ["anova"])
            self.assertIn("GRR015", out)
            self.assertEqual(run("study", path, "--method", "avr")[0], 2)

    def test_samples_expected(self):
        # file: (exit code, finding ids, worst result of both methods)
        expected = {
            "good.csv": (0, {"GRR010", "GRR013"}),
            "marginal.csv": (1, {"GRR010", "GRR013"}),
            "interaction.csv": (1, {"GRR010"}),
            "outlier_range.csv": (0, {"GRR010", "GRR013"}),
            "unbalanced.csv": (2, {"GRR003"}),
            "worked.csv": (1, {"GRR012", "GRR013"}),
        }
        for name, (code, ids) in expected.items():
            got, out, _ = sample_run(name)
            doc = json.loads(out)
            self.assertEqual(got, code, name)
            self.assertEqual({f["id"] for f in doc["findings"]}, ids, name)
        doc = json.loads(sample_run("good.csv")[1])
        self.assertGreaterEqual(doc["methods"]["avr"]["ndc"], 5)
        self.assertGreaterEqual(doc["methods"]["anova"]["ndc"], 5)
        doc = json.loads(sample_run("outlier_range.csv")[1])
        self.assertTrue(any("P07/B" in f["message"] for f in doc["findings"]))
        doc = json.loads(sample_run("interaction.csv")[1])
        self.assertLess(doc["methods"]["anova"]["details"]["p_po"], 0.05)
        self.assertFalse(doc["methods"]["anova"]["details"]["pooled"])
        marginal = json.loads(sample_run("marginal.csv")[1])["methods"]
        self.assertEqual({m["result"] for m in marginal.values()}, {"marginal"})

    def test_generator_is_stable(self):
        path = SAMPLES.parent / "tools" / "gen_samples.py"
        spec = importlib.util.spec_from_file_location("gen_samples", path)
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        with tempfile.TemporaryDirectory() as tmp:
            gen.OUT = Path(tmp)
            gen.main()
            for committed in SAMPLES.glob("*.csv"):
                self.assertEqual(committed.read_text(encoding="utf-8").replace("\r\n", "\n"),
                                 (Path(tmp) / committed.name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
