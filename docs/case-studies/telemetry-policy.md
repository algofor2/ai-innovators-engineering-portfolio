# From telemetry to a deterministic decision

## Engineering question

How should a host observation become a scaling signal without treating a transient sample as sustained pressure?

The source separates collection, summary construction and policy evaluation. This case study examines those boundaries and the information preserved across them. It is a retrospective source analysis; neither an internship date nor an individual owner is inferred from the design.

## Trace the implementation

```mermaid
flowchart TB
  A[psutil samples] --> B[Collector buffer]
  B --> C[CPU and RAM summary]
  C --> D[Threshold classification]
  D --> E[Consecutive-state history]
  E --> F[Action signal]
  C --> G[(SQLite record)]
  C --> H[Latest-summary callback]
```

| Boundary | Source responsibility | Question a reviewer can verify |
| --- | --- | --- |
| Sampling | `collector/metrics_collector.py` | What does one sample represent, and which units are retained? |
| Summarization | Collector buffer and flush logic | Does a decision use a single observation or an aggregate? |
| Classification | `check_thresholds()` | Which branch wins when CPU is low but RAM is high? |
| Debounce | `get_action_required()` | Does a normal observation interrupt a consecutive run? |
| Integration | `main._on_metrics_flush()` | Which event or notification follows a policy signal? |

## Policy behavior worth discussing

At the audited July snapshot, high CPU **or** high RAM is checked first. The low-resource condition then checks CPU. This branch order means the policy is asymmetric: scale-in does not require both CPU and RAM to be low.

The following is a deterministic reasoning example, not measured host data. With CPU-high 85, RAM-high 90, CPU-low 20 and a debounce count of three:

| Input sequence | Expected policy output | Reason |
| --- | --- | --- |
| Three observations of CPU 90 / RAM 40 | `scale_out` on the third observation | Sustained high CPU |
| Three observations of CPU 10 / RAM 95 | `scale_out` on the third observation | High RAM takes priority over low CPU |
| Three observations of CPU 10 / RAM 80 | `scale_in` on the third observation | CPU is low; RAM does not cross the high threshold |
| High, normal, high | `no_action` | No consecutive run of three matching states |

An interview discussion should distinguish a visible policy choice from evidence that the policy is appropriate for a workload. The supplied records do not establish threshold tuning, false-alert reduction or the business cost of a delayed action.

## Tradeoff: inspectability versus workload sensitivity

A fixed rule can be inspected without querying a model. Debounce adds temporal context without a forecasting model. Its delay depends on how often policy observations arrive; multiplying a configured sampling interval by three is not a valid delay estimate unless the policy invocation cadence is also established.

These properties make the mechanism explainable, but they do not establish decision quality. A workload with persistent memory pressure, a CPU burst or long initialization time may need a different policy and evaluation objective.

## Cross-component issue identified in source review

The deterministic policy emits `scale_out` / `scale_in`, while the vertical action adapter accepts `scale_up` / `scale_down`. A source-level trace therefore needs an explicit vocabulary mapping or a documented rejection boundary. This archive records the mismatch as a review finding; it does not claim an incident, a completed fix or a production deployment.

## Validation that exists

The repository includes threshold/debounce tests. A later, independent equivalence test compares the reconstructed policy with the actual source under the experiment's stated thresholds, including boundary inputs and a seeded sequence. That supports equivalence under those conditions, not production safety.

Reproduce the independent experiment from [Reproducibility](../getting-started.md). Inspect the distinction between measured synthetic call timings and application performance in [Impact](../impact.md).

## What would strengthen the evidence

A representative labeled observation sequence, explicit policy invocation cadence, false-positive/false-negative definitions and a consequence model would permit an effectiveness evaluation. Compare policies under the same sequence and report decision delay separately from Python execution time.

## Attribution and source trail

Supporting records: E01 and E02. Implementation ownership beyond Git snapshot authorship remains unconfirmed. This analysis was prepared after the selected reporting period.

- Source: `smartscale/collector/noise_filter.py`
- Integration: `smartscale/main.py`
- Independent check: `smartscale/tests/test_portfolio_policy.py`
- [Full architecture](../architecture.md) · [Daily source-review archive](../timeline.md)
