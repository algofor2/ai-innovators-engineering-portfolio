from common import ROOT, read, write
from validate_evidence import validate

def metrics():
    validate()
    people = read("evidence/contribution-manifest.yaml")["contributors"]
    total = sum(p["historical_commits"] for p in people.values())
    return {"scope": "historical baseline e38b8e4; Git metadata only", "authored_commits": {
        key: {"count": p["historical_commits"], "commit_share_percent": p["historical_commits"] / total * 100 if total else None}
        for key, p in people.items()}, "production_performance": "Not measured", "shared_outcomes": "Pending evidence"}

if __name__ == "__main__":
    data = metrics()
    write("reports/generated/metrics.json", data)
    lines = ["# Impact dashboard", "", "Historical Git snapshot only. Commit share is not overall engineering contribution.", "", "| Contributor | Authored commits | Commit share |", "| --- | --- | --- |"]
    lines += [f"| {name} | {value['count']} | {value['commit_share_percent']:.0f}% |" for name,value in data["authored_commits"].items()]
    lines += ["", "Production performance: **Not measured**. Shared outcomes: **Pending evidence**.", "", "PRs, reviews and resolved issues: **Not supplied**. No percentage optimization claim is supported."]
    raw = ROOT/"benchmarks/raw-results/policy.json"
    if raw.exists():
        d = read("benchmarks/raw-results/policy.json")
        lines += ["", "## Independent offline experiment", "", f"Measured {d['measured_at']}; {d['config']['samples']} synthetic calls per repetition, {len(d['runs'])} repetitions. Raw results remain unverified. These are policy-call timings, not inference or network request latency.", "", "![Synthetic policy P95 latency](assets/policy.svg)"]
        dest = ROOT/"docs/assets/policy.svg"
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes((ROOT/"benchmarks/visualizations/policy.svg").read_bytes())
    (ROOT/"docs/impact.md").write_text("\n".join(lines)+"\n")
