# Reproducibility and measurement

The independent offline threshold/debounce experiment was created after the requested internship period. It models the policy visible in `smartscale/collector/noise_filter.py`; it is not a company workload or a performance comparison. It does not import the application, read host processes, call AI providers or resize infrastructure.

Run `python scripts/run_benchmark.py --seed 42 --samples 10000 --repetitions 5`. Outputs: raw JSON, per-repetition CSV, Markdown summary and SVG plot. Configurations, seed, Python/platform/CPU-count, Git revision/dirty flag, UTC timestamp, workload hash and raw per-sample timings are recorded. No hardware serials, hostnames or environment variables are collected.

Generate uniformly distributed synthetic CPU/RAM percentages from a fixed seed. Classify high at CPU >= 85 or RAM >= 90, low at CPU <= 20, otherwise normal; require three consecutive statuses. These are explicitly independent experiment settings, not asserted application defaults. Timing uses `perf_counter_ns`; P95 uses linear interpolation at `(n-1)*0.95`. RPS is samples divided by total timed seconds. Repetitions share inputs; no warmup is excluded. Timer overhead, interpreter noise and synthetic distributions dominate tiny calls. This is a methodology demonstration, not capacity planning.

Raw outputs stay unverified until provenance/schema validation and reviewer approval. Verified-results is intentionally absent until a result qualifies. No baseline/optimized percentage is emitted.


## Portfolio commands

```sh
python -m pip install -r requirements-portfolio.txt
python scripts/validate_evidence.py
python -m unittest discover -s tests -v
python scripts/run_benchmark.py
python scripts/generate_metrics.py
python scripts/generate_reports.py
python scripts/build_site.py
```

Run original application tests separately from `smartscale/` after installing its requirements. Do not start the service, seed operational storage or contact providers during portfolio checks. Final PDF generation and Pages deployment are gated; draft local generation remains available.
