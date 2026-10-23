import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads((ROOT / path).read_text())

def write(path, value):
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")

def reduction(baseline, new):
    if not all(math.isfinite(x) for x in (baseline, new)) or baseline <= 0 or new < 0:
        raise ValueError("Measurements require a finite positive baseline and nonnegative new value")
    return (baseline - new) / baseline * 100

def percentile(values, q):
    if not values or not 0 <= q <= 1 or not all(math.isfinite(x) for x in values):
        raise ValueError("Finite samples and quantile in [0,1] required")
    ordered = sorted(values)
    rank = (len(ordered) - 1) * q
    lo = int(rank)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (rank - lo)
