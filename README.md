# gage-rr-calculator

[![ci](https://github.com/andrew-myers-collab/gage-rr-calculator/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/gage-rr-calculator/actions/workflows/ci.yml)

A gage repeatability and reproducibility (Gage R&R) study is often done in a spreadsheet with copied constants. A wrong constant, a missing trial, or a range outlier then gives a wrong %GRR that nobody sees. This tool reads a crossed study data set (parts x operators x trials), checks the design, calculates the study with the average-and-range method and the ANOVA method, and prints the variance components, %GRR, number of distinct categories (ndc), and a result band: acceptable, marginal, or not acceptable. It uses the Python standard library only.

## Quick start

```
python -m grr study samples/good.csv
python -m grr study samples/marginal.csv --tolerance 6.0
python -m grr check samples/unbalanced.csv
python -m grr constants
python -m unittest discover -s tests -t .
```

Demo (exit code 1): `python -m grr study samples/marginal.csv --tolerance 2.0`

Commands:
- `study FILE.csv [--method avr|anova|both] [--tolerance T] [--alpha A] [--format text|json]`. Default method `both`, default alpha 0.05 (interaction test). Exit 0: every method run gives "acceptable". Exit 1: any method gives "marginal" or "not acceptable". Exit 2: input error (GRR001 to GRR004).
- `check FILE.csv [--format text|json]` prints the design and the findings. Exit 0: no error. Exit 2: error.
- `constants` prints the K1, K2, K3, and D4 table.

## Input format

CSV, UTF-8, header required, columns in any order: `part` (text), `operator` (text), `trial` (integer >= 1), `value` (number, any unit). Extra columns are ignored. A blank `value` is a missing cell (GRR003).

```
part,operator,trial,value
P01,A,1,10.0
P01,A,2,10.2
P02,A,1,12.0
```

The design must be crossed and balanced: 2 to 30 parts, 2 or 3 operators, 2 or 3 trials, and the same trial count in every part x operator cell.

## Methods

p = parts, o = operators, r = trials. All formulas are in the code under `grr/avr.py` and `grr/anova.py`.

Average and range (2 to 10 parts):

1. R_barbar = mean of all cell ranges. EV = R_barbar x K1.
2. X_diff = max operator mean - min operator mean. AV = sqrt((X_diff x K2)^2 - EV^2 / (p x r)). If the term under the root is negative, AV = 0 (GRR014).
3. GRR = sqrt(EV^2 + AV^2). Rp = max part mean - min part mean. PV = Rp x K3. TV = sqrt(GRR^2 + PV^2).
4. %EV, %AV, %GRR, %PV = 100 x value / TV. %contribution = 100 x value^2 / TV^2.
5. Range check: UCL_R = D4 x R_barbar. A cell range above UCL_R gives GRR010.

With more than 10 parts the avr method is skipped (GRR015). The ANOVA method still runs.

ANOVA (two-way crossed, random effects):

1. SS_part = o r sum (part mean - grand mean)^2. SS_op = p r sum (op mean - grand mean)^2. SS_err = sum (y - cell mean)^2. SS_tot = sum (y - grand mean)^2. SS_po = SS_tot - SS_part - SS_op - SS_err. The code calculates SS_po as r x sum (cell mean - part mean - op mean + grand mean)^2. This is the same number and has no rounding drift.
2. df: part p-1, operator o-1, interaction (p-1)(o-1), error p o (r-1). MS = SS / df.
3. F_po = MS_po / MS_err. The p-value is the F upper tail, `sf(F, df1, df2) = I_x(df2/2, df1/2)` with `x = df2 / (df2 + df1 F)`. The regularized incomplete beta uses a continued fraction (Lentz), 200 iterations, eps 1e-12. If MS_err is 0, p = 0 when MS_po > 0, else p = 1.
4. Interaction not pooled (p < alpha): var_rep = MS_err; var_po = (MS_po - MS_err) / r; var_op = (MS_op - MS_po) / (p r); var_part = (MS_part - MS_po) / (o r).
5. Interaction pooled (p >= alpha, GRR013): MS_pool = (SS_po + SS_err) / (df_po + df_err); var_rep = MS_pool; var_po = 0; var_op = (MS_op - MS_pool) / (p r); var_part = (MS_part - MS_pool) / (o r).
6. A negative component is set to 0 (GRR014). var_AV = var_op + var_po. var_GRR = var_rep + var_AV. var_tot = var_GRR + var_part. %study var = 100 x sqrt(var_x / var_tot). %contribution = 100 x var_x / var_tot.

Both methods:

- %tolerance = 100 x 6 x sigma_x / T.
- ndc = floor(1.41 x sigma_part / sigma_GRR), minimum 1. If sigma_GRR = 0, ndc is "inf" (JSON null) and the result uses %GRR only.

Constants (typed from the AIAG MSA Reference Manual, 4th Edition, 2010; K1 by trials, K2 by operators, K3 by parts, D4 by trials). A joint AIAG and VDA revision was not confirmed as released when this was written, so check the edition your customer requires.

| index | K1 | K2 | K3 | D4 |
|---|---|---|---|---|
| 2 | 0.8862 | 0.7071 | 0.7071 | 3.267 |
| 3 | 0.5908 | 0.5231 | 0.5231 | 2.574 |
| 4 | | | 0.4467 | |
| 5 | | | 0.4030 | |
| 6 | | | 0.3742 | |
| 7 | | | 0.3534 | |
| 8 | | | 0.3375 | |
| 9 | | | 0.3249 | |
| 10 | | | 0.3146 | |

## Sample output

`python -m grr study samples/marginal.csv` (exit 1):

```
file: samples/marginal.csv
design: 10 parts x 3 operators x 3 trials (90 readings)

method: avr
source                    variance     std_dev  %contribution  %study_var
Repeatability (EV)         0.01894      0.1376            1.3        11.2
Reproducibility (AV)     0.0008859     0.02976            0.1         2.4
GRR                        0.01983      0.1408            1.3        11.4
Part (PV)                    1.495       1.223           98.7        99.3
Total                        1.515       1.231          100.0       100.0
ndc: 12
result: marginal (%GRR 11.4 %; ndc 12)

method: anova
source                    variance     std_dev  %contribution  %study_var
Repeatability (EV)         0.01959        0.14            1.9        13.8
Reproducibility (AV)     0.0008965     0.02994            0.1         2.9
Operator                 0.0008965     0.02994            0.1         2.9
Part x Operator                  0           0            0.0         0.0
GRR                        0.02049      0.1431            2.0        14.1
Part (PV)                    1.013       1.007           98.0        99.0
Total                        1.034       1.017          100.0       100.0
ndc: 9
result: marginal (%GRR 14.1 %; ndc 9)

findings:
  GRR010 warning: cell P06/C range 0.605 is above UCL_R 0.5997
  GRR013 info: anova: interaction pooled (p 0.4088 >= alpha 0.05)

result: avr marginal, anova marginal
```

With `--tolerance 2.0` the tolerance band is narrow (6 x 0.14 / 2.0 is about 42 %), so both methods give "not acceptable". With `--tolerance 6.0` both give "marginal".

## Result rules

- %GRR < 10: acceptable. 10 <= %GRR <= 30: marginal. %GRR > 30: not acceptable.
- %GRR is %study var. With `--tolerance`, it is the larger of %study var and %tolerance.
- ndc < 5 lowers "acceptable" to "marginal".

Findings:

| ID | Severity | Meaning |
|---|---|---|
| GRR001 | error | File not readable, no header, or a required column missing |
| GRR002 | error | A `value` or `trial` does not parse, or a number is not finite |
| GRR003 | error | Not balanced, a blank value, or a duplicate trial number |
| GRR004 | error | Fewer than 2 parts, operators outside 2..3, trials outside 2..3, more than 30 parts, or all values equal |
| GRR010 | warning | A cell range is above UCL_R (one finding per cell) |
| GRR011 | warning | ndc < 5 |
| GRR012 | info | Fewer than 10 parts or fewer than 3 operators |
| GRR013 | info | ANOVA interaction pooled |
| GRR014 | warning | A variance component estimate was negative and set to 0 |
| GRR015 | info | avr skipped (more than 10 parts) |

JSON output (`--format json`) has the keys `file`, `design`, `methods`, and `findings`. Keys are sorted. Floats are rounded to 6 places.

## Sample files and expected results

`python tools/gen_samples.py` writes the files in `samples/` (seed 71). The output is the same on every run. The test `test_samples_expected` checks this table.

| File | Exit | Finding IDs | Note |
|---|---|---|---|
| good.csv | 0 | GRR010, GRR013 | 10 x 3 x 3; acceptable, ndc >= 5; one cell range is just above UCL_R by chance |
| marginal.csv | 1 | GRR010, GRR013 | repeat sd 0.15, operator C bias +0.10; both methods marginal |
| interaction.csv | 1 | GRR010 | operator B reads high on parts 6 to 10; interaction p < 0.05, not pooled |
| outlier_range.csv | 0 | GRR010, GRR013 | good.csv with one P07/B trial shifted by 0.5; GRR010 names P07/B |
| unbalanced.csv | 2 | GRR003 | one trial removed |
| worked.csv | 1 | GRR012, GRR013 | the worked example below |

## Worked example

Parts P1 and P2, operators A and B, 2 trials. A: P1 10.0, 10.2; P2 12.0, 12.2. B: P1 10.4, 10.6; P2 12.4, 12.6 (`samples/worked.csv`).

- avr: EV 0.17724, AV 0.26860, GRR 0.32181, PV 1.41420, TV 1.45035, %GRR 22.19, ndc 6. With tolerance 4.0, avr %tolerance is 48.27.
- anova: SS_part 8.0, SS_op 0.32, SS_po 0, SS_err 0.08. The interaction is pooled. MS_pool 0.016, var_op 0.076, var_part 1.996, var_GRR 0.092, %GRR 20.99, ndc 6.

The tests `test_worked_example` check these numbers.

## Design notes

- Both methods run by default. The avr method is the common AIAG form and is easy to check by hand. ANOVA separates the operator and interaction terms and gives a significance test. A large gap between the two is a signal to look at the data.
- The interaction is pooled when its F-test is not significant (p >= alpha). This follows the usual practice. It gives more degrees of freedom to the repeatability estimate. Use `--alpha 1.0` to keep the interaction term in most cases, or `--alpha 0.0` to always pool.
- Only balanced, crossed studies are accepted. A missing cell makes the sums of squares in this form wrong, and a guess would hide the problem. The tool reports GRR003 and stops.
- The tool prints a calculated result band only. It does not decide if a gage is fit for use.

## Limits

Out of scope: nested (destructive) studies; unbalanced or missing-cell ANOVA; attribute agreement (kappa); bias, linearity, and stability studies; type 1 gage study (Cg, Cgk); total variation from a known process sigma; charts or SVG output; spreadsheet (.xlsx) input; confidence intervals on variance components; more than 3 operators or trials.

The avr method needs 2 to 10 parts. With `--method avr` and more than 10 parts, no method can run and the exit code is 2.

## References

- AIAG Measurement Systems Analysis (MSA) Reference Manual, 4th Edition, 2010. Source of the average-and-range form, the K constants, the acceptance bands, and ndc. No tables, figures, or example data are copied.
- ISO 22514-7:2021, capability of measurement processes. Context only. The tool does not calculate its indices.
- NIST/SEMATECH e-Handbook of Statistical Methods, section 2.4 (gauge R&R studies) and section 1.3.6.6.5 (F distribution).

All data is synthetic. The tool calculates the numbers; a qualified person decides if a measurement system is fit for use.
