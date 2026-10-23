# Engineering impact and attribution

At the historical baseline, Mustafa has two authored commits and Alperen has zero. Commit share is not engineering impact. PRs, reviews, resolved issues, authored reports and shared deliverables have no verified individual accounting source.

Production latency, P50/P95/P99, throughput, tokens/s, cold start, GPU memory, CPU/RAM efficiency, cost savings, error rate and reliability: **Not measured**. Existing mocked tests and dashboard seed values do not establish these metrics.

The generated dashboard reports only registry counts and offline synthetic experiment results. No optimization percentage is claimed. For future comparisons use `(baseline-new)/baseline*100` for reductions; reject a zero/non-finite baseline, preserve units, paired conditions and raw files, and record repetitions, hardware, date, dependency versions, warmup and uncertainty. Throughput increases need the opposite numerator direction. Do not infer causality from unpaired runs.
