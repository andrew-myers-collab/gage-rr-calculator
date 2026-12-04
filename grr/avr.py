"""Average-and-range method (AIAG form)."""
import math
from statistics import fmean

from . import report
from .constants import D4, K1, K2, K3, MAX_AVR_PARTS
from .data import Finding


def cell_ranges(study):
    return {key: max(v) - min(v) for key, v in study.cells.items()}


def range_findings(study):
    """GRR010: one warning per cell range above UCL_R."""
    ranges = cell_ranges(study)
    rbb = fmean(ranges.values())
    ucl = D4[study.trials] * rbb
    return [Finding("GRR010", "warning",
                    f"cell {p}/{o} range {rng:.4g} is above UCL_R {ucl:.4g}")
            for (p, o), rng in ranges.items() if rng > ucl]


def compute(study, tolerance=None):
    """Return (result or None, findings)."""
    p, o, r = len(study.parts), len(study.operators), study.trials
    if p > MAX_AVR_PARTS or p not in K3:
        return None, [Finding("GRR015", "info", "avr needs 2 to 10 parts; avr skipped")]
    findings = []
    rbb = fmean(cell_ranges(study).values())
    ev = rbb * K1[r]
    op_means = [fmean(v for (_, op), vals in study.cells.items() if op == name for v in vals)
                for name in study.operators]
    x_diff = max(op_means) - min(op_means)
    term = (x_diff * K2[o]) ** 2 - ev ** 2 / (p * r)
    if term < 0:
        av = 0.0
        findings.append(Finding("GRR014", "warning",
                                "avr: reproducibility estimate was negative and set to 0"))
    else:
        av = math.sqrt(term)
    grr = math.hypot(ev, av)
    part_means = [fmean(v for (pt, _), vals in study.cells.items() if pt == name for v in vals)
                  for name in study.parts]
    rp = max(part_means) - min(part_means)
    pv = rp * K3[p]
    tv = math.hypot(grr, pv)
    res, more = report.build("avr", ev ** 2, av ** 2, pv ** 2, tolerance, details={
        "ev": ev, "av": av, "grr": grr, "pv": pv, "tv": tv, "r_barbar": rbb,
        "x_diff": x_diff, "rp": rp, "ucl_r": D4[r] * rbb})
    return res, findings + more
