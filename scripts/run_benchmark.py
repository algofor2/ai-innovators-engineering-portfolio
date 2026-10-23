"""Independent, offline policy reconstruction. No original application imports."""
import argparse
import csv
import hashlib
import json
import os
import platform
import random
import subprocess
import time
from datetime import datetime, timezone
from common import ROOT, percentile, write

def policy(cpu, ram, history):
    state = "high" if cpu >= 85 or ram >= 90 else "low" if cpu <= 20 else "normal"
    history.append(state)
    del history[:-3]
    return ("scale_out" if state == "high" else "scale_in") if len(history) == 3 and state in ("high", "low") and all(x == state for x in history) else "no_action"

def run(seed, samples, repetitions):
    if samples < 1 or repetitions < 1:
        raise ValueError("Positive sample and repetition counts required")
    rng = random.Random(seed)
    workload = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(samples)]
    runs = []
    for repetition in range(repetitions):
        history, timings, actions = [], [], {"scale_in": 0, "scale_out": 0, "no_action": 0}
        for cpu, ram in workload:
            start = time.perf_counter_ns()
            action = policy(cpu, ram, history)
            timings.append(time.perf_counter_ns() - start)
            actions[action] += 1
        runs.append({"repetition": repetition, "timings_ns": timings, "actions": actions,
                     "p50_ns": percentile(timings, .5), "p95_ns": percentile(timings, .95),
                     "p99_ns": percentile(timings, .99), "mean_ns": sum(timings)/samples,
                     "rps": samples / (sum(timings) / 1e9)})
    return {"schema_version": 1, "category": "reproducible post-internship experiment", "verified": False,
            "owner": "unknown", "measured_at": datetime.now(timezone.utc).isoformat(),
            "environment": {"python": platform.python_version(), "platform": platform.platform(),
                            "machine": platform.machine(), "processor": platform.processor() or "Not reported",
                            "logical_cpus": os.cpu_count(), "dependencies": "Python standard library only"},
            "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "git_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
            "runner_sha256": hashlib.sha256((ROOT/"scripts/run_benchmark.py").read_bytes()).hexdigest(),
            "config": {"seed": seed, "samples": samples, "repetitions": repetitions, "cpu_high": 85,
                       "ram_high": 90, "cpu_low": 20, "debounce": 3, "warmup": 0},
            "workload_sha256": hashlib.sha256(json.dumps(workload).encode()).hexdigest(), "runs": runs}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--samples", type=int, default=10000)
    p.add_argument("--repetitions", type=int, default=5)
    a = p.parse_args()
    result = run(a.seed, a.samples, a.repetitions)
    write("benchmarks/raw-results/policy.json", result)
    out = ROOT / "benchmarks/raw-results"
    with (out/"policy.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=["repetition", "mean_ns", "p50_ns", "p95_ns", "p99_ns", "rps"])
        writer.writeheader()
        writer.writerows({k: r[k] for k in writer.fieldnames} for r in result["runs"])
    rows = ["# Offline synthetic policy results", "", "Post-internship reconstruction; unverified raw results; no production inference.", "", "| Repetition | P95 ns | Calls/s |", "| --- | --- | --- |"]
    rows += [f"| {r['repetition']} | {r['p95_ns']:.1f} | {r['rps']:.0f} |" for r in result["runs"]]
    (out/"summary.md").write_text("\n".join(rows)+"\n")
    plot = ROOT/"benchmarks/visualizations/policy.svg"
    plot.parent.mkdir(exist_ok=True)
    maximum = max(r["p95_ns"] for r in result["runs"]) or 1
    bars = ''.join(f'<rect x="100" y="{50+i*38}" width="{400*r["p95_ns"]/maximum}" height="22" fill="#167d9a"/><text x="15" y="{66+i*38}">Run {i+1}</text><text x="520" y="{66+i*38}">{r["p95_ns"]:.0f} ns</text>' for i,r in enumerate(result["runs"]))
    plot.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="680" height="{100+38*len(result["runs"])}" role="img" aria-label="Synthetic policy P95 latency per repetition"><rect width="100%" height="100%" fill="white"/><g font-family="sans-serif" font-size="14"><text x="15" y="25">Synthetic policy P95 latency - post-internship, unverified</text>{bars}</g></svg>')
    print("Wrote raw JSON, CSV, summary and SVG; results remain unverified.")

if __name__ == "__main__":
    main()
