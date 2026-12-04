"""Build results, classify them, and format text and JSON output."""
import json
import math

from .constants import NDC_FACTOR
from .data import Finding

ROWS = (("rep", "Repeatability (EV)"), ("av", "Reproducibility (AV)"),
        ("op", "Operator"), ("po", "Part x Operator"), ("grr", "GRR"),
        ("part", "Part (PV)"), ("tot", "Total"))


def classify(pct, ndc):
    """Return the result band for a %GRR and an ndc (None = infinite)."""
    if pct < 10:
        band = "acceptable"
    elif pct <= 30:
        band = "marginal"
    else:
        band = "not acceptable"
    if band == "acceptable" and ndc is not None and ndc < 5:
        band = "marginal"
    return band


def _pct(num, den):
    return 100.0 * num / den if den > 0 else 0.0


def build(method, var_rep, var_av, var_part, tolerance=None,
          var_op=None, var_po=None, details=None):
    """Build one method result from variance components. Return (result, findings)."""
    var_grr = var_rep + var_av
    var_tot = var_grr + var_part
    variances = {"rep": var_rep, "av": var_av, "op": var_op, "po": var_po,
                 "grr": var_grr, "part": var_part, "tot": var_tot}
    comps = {}
    for key, var in variances.items():
        if var is None:
            continue
        sigma = math.sqrt(var)
        comp = {"variance": var, "std_dev": sigma,
                "pct_contribution": _pct(var, var_tot),
                "pct_study_var": _pct(sigma, math.sqrt(var_tot))}
        if tolerance:
            comp["pct_tolerance"] = 100.0 * 6.0 * sigma / tolerance
        comps[key] = comp
    sigma_grr, sigma_part = math.sqrt(var_grr), math.sqrt(var_part)
    ndc = None if sigma_grr == 0 else max(1, math.floor(NDC_FACTOR * sigma_part / sigma_grr))
    grr_pct = comps["grr"]["pct_study_var"]
    if tolerance:
        grr_pct = max(grr_pct, comps["grr"]["pct_tolerance"])
    findings = []
    if ndc is not None and ndc < 5:
        findings.append(Finding("GRR011", "warning", f"{method}: ndc {ndc} is below 5"))
    return {"method": method, "components": comps, "ndc": ndc,
            "grr_pct": grr_pct, "result": classify(grr_pct, ndc),
            "details": details or {}}, findings


def _round(obj):
    if isinstance(obj, float):
        return round(obj, 6)
    if isinstance(obj, dict):
        return {k: _round(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round(v) for v in obj]
    return obj


def dump_json(obj):
    return json.dumps(_round(obj), sort_keys=True, indent=2)


def _fmt_ndc(ndc):
    return "inf" if ndc is None else str(ndc)


def text_method(res):
    comps = res["components"]
    tol = "pct_tolerance" in comps["grr"]
    head = f"{'source':<22}{'variance':>12}{'std_dev':>12}{'%contribution':>15}{'%study_var':>12}"
    if tol:
        head += f"{'%tolerance':>12}"
    lines = [f"method: {res['method']}", head]
    for key, label in ROWS:
        if key not in comps:
            continue
        c = comps[key]
        line = (f"{label:<22}{c['variance']:>12.4g}{c['std_dev']:>12.4g}"
                f"{c['pct_contribution']:>15.1f}{c['pct_study_var']:>12.1f}")
        if tol:
            line += f"{c['pct_tolerance']:>12.1f}"
        lines.append(line)
    lines.append(f"ndc: {_fmt_ndc(res['ndc'])}")
    lines.append(f"result: {res['result']} (%GRR {res['grr_pct']:.1f} %; ndc {_fmt_ndc(res['ndc'])})")
    return "\n".join(lines)


def text_findings(findings):
    if not findings:
        return "findings: none"
    return "\n".join(["findings:"] + [f"  {f.id} {f.severity}: {f.message}" for f in findings])


def text_study(name, study, results, findings, tolerance=None):
    n = len(study.parts) * len(study.operators) * study.trials
    lines = [f"file: {name}",
             f"design: {len(study.parts)} parts x {len(study.operators)} operators "
             f"x {study.trials} trials ({n} readings)"]
    if tolerance:
        lines.append(f"tolerance: {tolerance:g}")
    for res in results.values():
        lines += ["", text_method(res)]
    lines += ["", text_findings(findings), "",
              "result: " + ", ".join(f"{m} {r['result']}" for m, r in results.items())]
    return "\n".join(lines)


def json_study(name, study, results, findings):
    return dump_json({
        "file": name,
        "design": {"parts": len(study.parts), "operators": len(study.operators),
                   "trials": study.trials},
        "methods": results,
        "findings": [f.to_dict() for f in findings]})


def text_check(name, study, findings):
    lines = [f"file: {name}"]
    if study:
        lines.append(f"design: {len(study.parts)} parts, {len(study.operators)} operators, "
                     f"{study.trials} trials, {len(study.cells)} cells")
    lines.append(text_findings(findings))
    return "\n".join(lines)


def json_check(name, study, findings):
    design = {}
    if study:
        design = {"parts": len(study.parts), "operators": len(study.operators),
                  "trials": study.trials, "cells": len(study.cells)}
    return dump_json({"file": name, "design": design,
                      "findings": [f.to_dict() for f in findings]})
