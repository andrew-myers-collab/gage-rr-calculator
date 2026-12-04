"""Shared test helpers."""
from pathlib import Path

from grr import data

SAMPLES = Path(__file__).resolve().parent.parent / "samples"

WORKED = """part,operator,trial,value
P1,A,1,10.0
P1,A,2,10.2
P2,A,1,12.0
P2,A,2,12.2
P1,B,1,10.4
P1,B,2,10.6
P2,B,1,12.4
P2,B,2,12.6
"""

# Operator means are equal, so operator variance estimates are negative.
EQUAL_OPS = """part,operator,trial,value
P1,A,1,10.0
P1,A,2,10.4
P2,A,1,12.0
P2,A,2,12.4
P1,B,1,10.2
P1,B,2,10.2
P2,B,1,12.2
P2,B,2,12.2
"""


def study_from(text):
    study, findings = data.parse(text)
    assert study is not None, findings
    return study


def sample(name):
    study, findings = data.load(SAMPLES / name)
    assert study is not None, findings
    return study
