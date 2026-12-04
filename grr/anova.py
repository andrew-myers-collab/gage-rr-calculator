"""Two-way crossed ANOVA with interaction (random effects)."""
from statistics import fmean

from . import fdist, report
from .data import Finding


def compute(study, alpha=0.05, tolerance=None):
    """Return (result, findings)."""
    parts, ops, r = study.parts, study.operators, study.trials
    p, o = len(parts), len(ops)
    cells = study.cells
    allv = [v for vals in cells.values() for v in vals]
    grand = fmean(allv)
    pm = {a: fmean(v for (pt, _), vals in cells.items() if pt == a for v in vals) for a in parts}
    om = {b: fmean(v for (_, op), vals in cells.items() if op == b for v in vals) for b in ops}
    cm = {k: fmean(vals) for k, vals in cells.items()}

    ss_part = o * r * sum((m - grand) ** 2 for m in pm.values())
    ss_op = p * r * sum((m - grand) ** 2 for m in om.values())
    ss_err = sum((v - cm[k]) ** 2 for k, vals in cells.items() for v in vals)
    ss_tot = sum((v - grand) ** 2 for v in allv)
    # Same value as SS_tot - SS_part - SS_op - SS_err, but exact in floating point.
    ss_po = r * sum((cm[(a, b)] - pm[a] - om[b] + grand) ** 2 for a in parts for b in ops)

    df_part, df_op = p - 1, o - 1
    df_po, df_err = (p - 1) * (o - 1), p * o * (r - 1)
    ms_part, ms_op = ss_part / df_part, ss_op / df_op
    ms_po, ms_err = ss_po / df_po, ss_err / df_err

    noise = 1e-12 * ss_tot  # below this, a sum of squares is rounding error
    if ms_err <= noise / df_err:
        p_po = 0.0 if ss_po > noise else 1.0
        f_po = float("inf") if p_po == 0.0 else 0.0
    else:
        f_po = ms_po / ms_err
        p_po = fdist.sf(f_po, df_po, df_err)

    findings = []
    pooled = p_po >= alpha
    if pooled:
        ms_pool = (ss_po + ss_err) / (df_po + df_err)
        var_rep, var_po = ms_pool, 0.0
        var_op = (ms_op - ms_pool) / (p * r)
        var_part = (ms_part - ms_pool) / (o * r)
        findings.append(Finding(
            "GRR013", "info",
            f"anova: interaction pooled (p {p_po:.4f} >= alpha {alpha:g})"))
    else:
        var_rep = ms_err
        var_po = (ms_po - ms_err) / r
        var_op = (ms_op - ms_po) / (p * r)
        var_part = (ms_part - ms_po) / (o * r)

    clamped = {}
    for name, var in (("operator", var_op), ("part x operator", var_po), ("part", var_part)):
        if var < 0:
            clamped[name] = 0.0
            findings.append(Finding(
                "GRR014", "warning",
                f"anova: {name} variance estimate was negative and set to 0"))
    var_op = max(var_op, 0.0)
    var_po = max(var_po, 0.0)
    var_part = max(var_part, 0.0)

    res, more = report.build(
        "anova", var_rep, var_op + var_po, var_part, tolerance,
        var_op=var_op, var_po=var_po, details={
            "alpha": alpha, "pooled": pooled, "f_po": None if f_po == float("inf") else f_po,
            "p_po": p_po,
            "ss": {"part": ss_part, "operator": ss_op, "part_operator": ss_po,
                   "error": ss_err, "total": ss_tot},
            "df": {"part": df_part, "operator": df_op, "part_operator": df_po, "error": df_err},
            "ms": {"part": ms_part, "operator": ms_op, "part_operator": ms_po, "error": ms_err}})
    return res, findings + more
