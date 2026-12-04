"""Write the synthetic sample files to samples/. Output is the same on every run."""
import random
import statistics
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "samples"
PARTS = [f"P{i:02d}" for i in range(1, 11)]
OPS = ["A", "B", "C"]


def make(repeat_sd, op_extra=None, op_high_from=None, op_high=None):
    """Return rows (part, operator, trial, value). Parts are the same in every file."""
    rng = random.Random(71)
    draws = [rng.gauss(0.0, 1.0) for _ in PARTS]
    mean, sd = statistics.fmean(draws), statistics.stdev(draws)
    # Scale the draws so the part sample sd is exactly 1.0.
    truth = {p: 10.0 + (d - mean) / sd for p, d in zip(PARTS, draws)}
    bias = {o: rng.gauss(0.0, 0.02) for o in OPS}
    for o, extra in (op_extra or {}).items():
        bias[o] += extra
    rows = []
    for p in PARTS:
        for o in OPS:
            shift = bias[o]
            if op_high and o == op_high[0] and PARTS.index(p) >= op_high[1]:
                shift += op_high[2]
            for t in (1, 2, 3):
                rows.append([p, o, t, truth[p] + shift + rng.gauss(0.0, repeat_sd)])
    return rows


def write(name, rows):
    lines = ["part,operator,trial,value"]
    lines += [f"{p},{o},{t},{v:.3f}" for p, o, t, v in rows]
    with open(OUT / name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")


def main():
    OUT.mkdir(exist_ok=True)
    good = make(0.03)
    write("good.csv", good)
    write("marginal.csv", make(0.15, op_extra={"C": 0.10}))
    write("interaction.csv", make(0.03, op_high=("B", 5, 0.30)))
    outlier = [list(r) for r in good]
    for row in outlier:
        if row[:3] == ["P07", "B", 2]:
            row[3] += 0.5
    write("outlier_range.csv", outlier)
    write("unbalanced.csv", good[:-1])
    worked = []
    for o, base in (("A", 0.0), ("B", 0.4)):
        for p, level in (("P1", 10.0), ("P2", 12.0)):
            worked += [[p, o, 1, level + base], [p, o, 2, level + base + 0.2]]
    write("worked.csv", worked)


if __name__ == "__main__":
    main()
