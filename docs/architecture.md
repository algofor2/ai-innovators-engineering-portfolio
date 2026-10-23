---
hide:
  - toc
---
# System architecture

**SmartScale · Host telemetry, resource decisions and operator review**

SmartScale connects a Python host collector, deterministic resource policy, persistent history, model-provider adapters and an operator-facing dashboard. The implementation is organized around separate observation, recommendation and action boundaries.

This is a source-level architecture reconstructed from the supplied repository. It describes the components and contracts; it does not establish a deployed Microsoft system.

## Component and data-flow map

![SmartScale component and data-flow map](assets/architecture-components.svg)

<details markdown="1">
<summary>View diagram source</summary>

```text
flowchart TB
    subgraph Host[Host observation]
        H[psutil resource samples] --> C[Collector thread and sample buffer]
        C --> P[Threshold classification and debounce]
    end
    subgraph State[State and scheduling]
        C --> D[(SQLite metric and event history)]
        C --> L[Latest summary protected by a lock]
        L --> S[Hourly analysis job]
        K[Nightly retention job] --> D
    end
    subgraph Advice[Recommendation boundary]
        S --> A[AI client and provider dispatch]
        D --> Q[Historical context and prompt assembly]
        Q --> A
        A --> V[JSON parsing and recommendation validation]
        A --> X[Retry and fallback handling]
        V --> N[Notification orchestration]
        X --> N
        P --> N
    end
    subgraph Review[Operator interaction and actions]
        N --> T[Telegram interaction]
        N --> W[Slack or Discord delivery]
        T --> B[Callback handling]
        B --> O[DigitalOcean action adapter]
    end
    D --> F[Flask HTML and JSON endpoints]
    R[React and Recharts dashboard] -. metrics and events fetch contract .-> F
    R -. API unavailable .-> M[Explicit synthetic fallback]
```

</details>

*Figure 1. Source-level relationships. The React fetch contract is present in the frontend; the diagram does not assert a verified live deployment. Policy `scale_out`/`scale_in` and vertical-action `scale_up`/`scale_down` vocabularies require an explicit integration contract.*

## Components, interfaces and concrete artifacts

| Component | Technologies | Inputs → outputs | Source |
| --- | --- | --- | --- |
| Host collector | Python, psutil, threads | Resource observations → buffered samples and summaries | `smartscale/collector/metrics_collector.py` |
| Decision policy | Python, consecutive-state history | CPU/RAM averages → high/low/normal → action signal | `smartscale/collector/noise_filter.py` |
| Persistent state | SQLite, SQL, JSON payloads | Observations/events → queryable records and temporal summaries | `smartscale/database/db_manager.py`, `schema.sql` |
| Orchestration | Python, schedule, locks/events | Latest summary and timers → analysis/cleanup callbacks | `smartscale/main.py` |
| AI advisory | requests, provider HTTP APIs | Telemetry and history → parsed/validated advice or fallback | `smartscale/analyzer/ai_client.py`, `prompts.py` |
| Statistical analysis | pandas, NumPy | Historical dataframes → anomaly/trend report structures | `smartscale/analyzer/trend_analyzer.py` |
| Notification delivery | Telegram, Slack, Discord adapters | Metrics and recommendation → formatted delivery attempt | `smartscale/notifier/` |
| Infrastructure action | DigitalOcean HTTP adapter, dry-run settings | Supported action and plan → simulated/provider operation | `smartscale/actions/vps_provider.py` |
| Backend dashboard | Flask, HTTP Basic authentication | Authenticated reads and stored rows → HTML/JSON | `smartscale/dashboard/app.py` |
| Frontend dashboard | React, Vite, Recharts | API responses or synthetic fallback → charts/cards/events | `smartscale/dashboard-ui/src/App.jsx` |

## One analysis cycle

![Scheduled advisory sequence](assets/architecture-analysis-cycle.svg)

<details markdown="1">
<summary>View diagram source</summary>

```text
sequenceDiagram
    participant C as Collector
    participant DB as SQLite
    participant Main as Main / scheduler
    participant AI as AI client
    participant Provider as Model provider
    participant N as Notifier
    C->>DB: Persist buffered summary
    C->>Main: on_flush(summary)
    Note over Main: Store latest summary under a lock
    Main->>AI: Scheduled recommendation request
    AI->>DB: Read historical context
    alt Local request budget permits an attempt
        AI->>Provider: Provider-specific HTTP request
        Provider-->>AI: Response or request failure
        Note over AI: Parse, validate and retry within configured bounds
    else Local request budget exhausted
        Note over AI: Return fallback without requesting advice
    end
    AI->>DB: Persist analysis event
    AI-->>Main: Recommendation or fallback
    Main->>N: Deliver metrics and recommendation
```

</details>

*Figure 2. The scheduled advisory path. Delivery does not by itself execute a cloud operation, establish recipient receipt or prove a recommendation correct.*

## State, concurrency and lifecycle

`main()` configures logging, validates settings, initializes SQLite, starts the collector, registers scheduled jobs and starts Telegram polling. The collector and main callbacks exchange the latest summary under a lock. Hourly analysis uses this shared summary alongside separately assembled historical context; it is not a claim that the latest dictionary itself contains an hour of samples.

SQLite connections are thread-local. The connection setup enables WAL and a busy timeout. These controls define how connections are used; they do not establish a measured concurrency limit. Shutdown signaling and collector stop behavior must be considered separately from provider-request timeouts.

## Retention and historical resolution

![Telemetry retention hierarchy](assets/architecture-retention.svg)

<details markdown="1">
<summary>View diagram source</summary>

```text
flowchart LR
    Raw[Raw metric rows] -->|Older than raw retention cutoff| Hourly[Hourly mean / P95 / maximum]
    Hourly -->|Older than hourly retention cutoff| Daily[Daily summaries]
    Events[Advisory event history] --- Separate[Separate from telemetry cleanup]
```

</details>

The cleanup implementation groups old raw records into hourly buckets and older hourly summaries into daily buckets. Aggregation changes the information retained: a daily summary cannot reconstruct the original observation sequence. Storage savings and repeated-cleanup integrity require their own measurements and tests.

## Failure boundaries and validation

| Boundary | Implemented mechanism | What still needs separate evidence |
| --- | --- | --- |
| Invalid startup settings | Configuration validation and startup error handling | Every supported deployment configuration |
| Transient load | Fixed thresholds and consecutive-state debounce | Effectiveness on representative workloads |
| Model unavailability or malformed advice | Local request control, parsing, validation, retries and fallback | Real-provider availability and recommendation accuracy |
| Concurrent state access | Summary lock and thread-local database connections | Sustained load, contention and shutdown behavior |
| Consequential cloud operations | Separate action adapter and dry-run path | Authorization, replay handling and live-operation safety |
| Demo provenance | Current Flask opt-in seeding and documented React fallback | End-to-end observed-data provenance in a deployment |

## Source evolution

The current Flask demo flag defaults off following independent maintenance on 21 October 2026. A later advisory diagnostic distinguishes local throttling from successful advice. The source-policy equivalence check is also a post-internship addition. These changes retain their later dates.

[Inspect tests and validation](validation.md) · [Read the project report](project.md) · [Explore the daily technical notes](timeline.md)
