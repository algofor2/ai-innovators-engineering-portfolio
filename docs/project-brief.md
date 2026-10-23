# SmartScale | Project brief

Resource telemetry → deterministic policy → AI advisory → operator review → infrastructure action

An independently authored engineering archive intended for backend, software and AI infrastructure applications. Contributor task attribution and internship affiliation remain under review.

## The engineering problem

A VPS operator needs to distinguish sustained resource pressure from transient observations and decide whether a capacity change is justified. A useful advisory system must preserve the meaning of its measurements, tolerate unavailable model providers and keep recommendations separate from consequential actions.

## The existing implementation

SmartScale combines a Python/psutil collector, buffered metric summaries, threshold/debounce policy, SQLite history and retention, provider-based AI recommendations, notification adapters and a cloud action boundary. Flask and React interfaces expose the presentation layer; their synthetic demo paths require explicit provenance treatment.

The source supports an architectural discussion spanning data collection, persistence, concurrency, model interfaces, failure handling and operator approval. It does not establish production deployment or measured business outcomes.

## Three substantive technical discussions

1. **Policy semantics.** High CPU or RAM is evaluated before the CPU-only scale-in branch. Consecutive-state debounce adds a temporal decision boundary. The interface between `scale_out` / `scale_in` policy signals and the vertical adapter's `scale_up` / `scale_down` vocabulary deserves an explicit contract.
2. **Advisory reliability.** Local throttling, provider failures, response validation and fallback are different operational states. A model confidence field and an approval button do not independently prove that a recommendation is correct or authorized.
3. **Data provenance.** Generated interface values must not become apparent host observations. Later independent maintenance makes Flask seeding default-off; remaining React fallback is documented separately.

## What can be inspected and reproduced

| Artifact | Evaluation value |
| --- | --- |
| Existing source and source fingerprints | Inspect implementation rather than relying on a promotional description |
| Three case studies | Follow concrete behavior, tradeoffs and unresolved boundaries |
| Isolated unit/integration tests | Check the specified behavior without operating paid providers |
| Offline policy experiment | Reproduce a stated synthetic workload and inspect raw timing provenance |
| Contribution/evidence registries | Separate artifact authorship, activity ownership and shared results |

[Open the validation map](validation.md) for paths, commands and limitations.

## Contributor and date boundaries

Intended contributors: Alperen Sümeroğlu and Mustafa Senoglu. Both supplied historical commits name Mustafa in Git metadata; individual task responsibilities are not yet attested. Alperen's local Git identity does not establish which modules he implemented.

The selected journal window is 29 June–28 July 2026. Source snapshots dated 22 June and 30 July are supporting context outside that interval. October experiments and fixes retain their actual later dates. No production improvement or daily attendance is claimed.

## Review path

[Telemetry and policy](case-studies/telemetry-policy.md) · [AI advisory boundaries](case-studies/advisory-boundaries.md) · [Data provenance](case-studies/data-provenance.md) · [Architecture](architecture.md) · [Contribution evidence](contributors.md)
