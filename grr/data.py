"""Read a crossed study CSV file and check the design."""
import csv
import io
import math
from collections import Counter
from dataclasses import dataclass

REQUIRED = ("part", "operator", "trial", "value")
MAX_PARTS = 30


@dataclass
class Finding:
    id: str
    severity: str
    message: str

    def to_dict(self):
        return {"id": self.id, "severity": self.severity, "message": self.message}


@dataclass
class Study:
    parts: list
    operators: list
    trials: int
    cells: dict  # (part, operator) -> list of values, ordered by trial number


def _err(code, message):
    return Finding(code, "error", message)


def load(path):
    """Read a file. Return (study or None, findings)."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        reason = getattr(exc, "strerror", None) or type(exc).__name__
        return None, [_err("GRR001", f"file not readable: {reason}")]
    return parse(text)


def parse(text):
    """Parse CSV text. Return (study or None, findings)."""
    reader = csv.DictReader(io.StringIO(text))
    names = [(n or "").strip() for n in (reader.fieldnames or [])]
    if not names:
        return None, [_err("GRR001", "no header row found")]
    reader.fieldnames = names
    missing = [c for c in REQUIRED if c not in names]
    if missing:
        return None, [_err("GRR001", "missing column: " + ", ".join(missing))]

    findings = []
    parts, operators = [], []
    cells = {}  # (part, operator) -> list of (trial, value or None)
    for line, row in enumerate(reader, start=2):
        if not any((v or "").strip() for k, v in row.items() if k is not None):
            continue  # skip blank lines
        part = (row["part"] or "").strip()
        oper = (row["operator"] or "").strip()
        if not part or not oper:
            findings.append(_err("GRR002", f"line {line}: empty part or operator"))
            continue
        try:
            trial = int((row["trial"] or "").strip())
            if trial < 1:
                raise ValueError
        except ValueError:
            findings.append(_err("GRR002", f"line {line}: trial is not an integer >= 1"))
            continue
        raw = (row["value"] or "").strip()
        value = None
        if raw:
            try:
                value = float(raw)
                if not math.isfinite(value):
                    raise ValueError
            except ValueError:
                findings.append(_err("GRR002", f"line {line}: value is not a finite number"))
                continue
        if part not in parts:
            parts.append(part)
        if oper not in operators:
            operators.append(oper)
        cells.setdefault((part, oper), []).append((trial, value))
        if value is None:
            findings.append(_err(
                "GRR003", f"line {line}: blank value for part {part}, operator {oper}, trial {trial}"))
    if any(f.id == "GRR002" for f in findings):
        return None, findings

    # Balance check: every part x operator cell needs the same trial count.
    counts = {(p, o): len(cells.get((p, o), [])) for p in parts for o in operators}
    expected = Counter(counts.values()).most_common(1)[0][0] if counts else 0
    for (p, o), n in counts.items():
        if n == 0:
            findings.append(_err("GRR003", f"no readings for part {p}, operator {o}"))
        elif n != expected:
            findings.append(_err(
                "GRR003", f"cell {p}/{o} has {n} trials; most cells have {expected}"))
        dup = [t for t, c in Counter(t for t, _ in cells.get((p, o), [])).items() if c > 1]
        if dup:
            findings.append(_err(
                "GRR003", f"cell {p}/{o} repeats trial number {', '.join(map(str, sorted(dup)))}"))
    balanced = not any(f.id == "GRR003" for f in findings)

    # Size checks.
    if len(parts) < 2:
        findings.append(_err("GRR004", "a study needs at least 2 parts"))
    if len(parts) > MAX_PARTS:
        findings.append(_err("GRR004", f"a study allows at most {MAX_PARTS} parts"))
    if not 2 <= len(operators) <= 3:
        findings.append(_err("GRR004", "a study needs 2 or 3 operators"))
    if balanced and not 2 <= expected <= 3:
        findings.append(_err("GRR004", "a study needs 2 or 3 trials"))
    if balanced and not findings:
        every = [v for lst in cells.values() for _, v in lst]
        if max(every) == min(every):
            findings.append(_err("GRR004", "all values are equal; no variation to study"))
    if any(f.severity == "error" for f in findings):
        return None, findings

    study = Study(parts, operators, expected, {
        key: [v for _, v in sorted(lst)] for key, lst in cells.items()})
    if len(parts) < 10 or len(operators) < 3:
        findings.append(Finding(
            "GRR012", "info",
            "study is smaller than the usual 10 parts x 3 operators x 3 trials"))
    return study, findings
