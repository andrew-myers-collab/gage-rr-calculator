"""Command line interface."""
import argparse
import sys

from . import anova, avr, constants, data, report


def _alpha(text):
    value = float(text)
    if not 0.0 <= value <= 1.0:
        raise argparse.ArgumentTypeError("alpha must be between 0 and 1")
    return value


def _tolerance(text):
    value = float(text)
    if not value > 0:
        raise argparse.ArgumentTypeError("tolerance must be greater than 0")
    return value


def _parser():
    parser = argparse.ArgumentParser(prog="grr", description="Gage R&R calculator")
    sub = parser.add_subparsers(dest="command", required=True)
    study = sub.add_parser("study", help="calculate a study")
    study.add_argument("file")
    study.add_argument("--method", choices=("avr", "anova", "both"), default="both")
    study.add_argument("--tolerance", type=_tolerance)
    study.add_argument("--alpha", type=_alpha, default=0.05,
                       help="significance level of the interaction test")
    study.add_argument("--format", choices=("text", "json"), default="text")
    check = sub.add_parser("check", help="check the design of a data file")
    check.add_argument("file")
    check.add_argument("--format", choices=("text", "json"), default="text")
    sub.add_parser("constants", help="print the K1, K2, K3 and D4 table")
    return parser


def _fail(args, findings):
    """Print input errors and return exit code 2."""
    if args.format == "json":
        print(report.dump_json({"file": args.file, "design": {}, "methods": {},
                                "findings": [f.to_dict() for f in findings]}))
    else:
        print(report.text_findings(findings), file=sys.stderr)
    return 2


def _study(args):
    study, findings = data.load(args.file)
    if study is None:
        return _fail(args, findings)
    findings = findings + avr.range_findings(study)
    results = {}
    if args.method in ("avr", "both"):
        res, more = avr.compute(study, args.tolerance)
        findings += more
        if res:
            results["avr"] = res
    if args.method in ("anova", "both"):
        res, more = anova.compute(study, args.alpha, args.tolerance)
        findings += more
        results["anova"] = res
    if not results:
        return _fail(args, findings)
    if args.format == "json":
        print(report.json_study(args.file, study, results, findings))
    else:
        print(report.text_study(args.file, study, results, findings, args.tolerance))
    return 0 if all(r["result"] == "acceptable" for r in results.values()) else 1


def _check(args):
    study, findings = data.load(args.file)
    if study:
        findings = findings + avr.range_findings(study)
    if args.format == "json":
        print(report.json_check(args.file, study, findings))
    else:
        print(report.text_check(args.file, study, findings))
    return 0 if study else 2


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.command == "study":
        return _study(args)
    if args.command == "check":
        return _check(args)
    print(constants.table_text())
    return 0
