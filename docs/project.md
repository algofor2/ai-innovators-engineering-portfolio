# Project report | SmartScale

**Resource monitoring, decision policy and AI-assisted infrastructure advice**

**Program context:** Microsoft Türkiye · AI Innovators Internship Program, Summer 2026. Supplied completion certificates are dated **17 August 2026**; [view the documents](certificates.md). The certificates do not state formal employment titles or individual start/end dates. This is an independently authored technical archive.

[Technical work](index.md) · [Daily journal](timeline.md)

![SmartScale dashboard demonstration with synthetic data](assets/dashboard-demo.jpg)

*English documentation rendering of the original Flask interface, 22 October 2026. Synthetic data; [visual provenance](screenshots.md).*

## Executive summary

Existing source implements collection, policy decisions, persistence, provider-based recommendations and notification adapters. E01 and E02 establish snapshots. They do not establish company deployment or measured business impact. Contributor attribution is limited to Git metadata.

## Problem and constraints

A VPS operator needs a compact resource history and a decision about increasing or reducing resources. Sampling noise, transient spikes, third-party failures and consequential scaling actions constrain the design. Source defaults and README descriptions have drifted; source behavior takes precedence for this analysis.

## Background and baseline

The initial June snapshot is a source baseline, not a timed performance baseline. psutil supplies host measurements; SQLite stores records; Flask exposes metrics. An older README describes moving averages and z-score filtering, while the current noise filter uses fixed CPU/RAM thresholds and consecutive-state debounce. The separate pandas trend analyzer does not prove that forecasts drive production scaling.

## Approach and data flow

The collector summarizes measurements, persists them and notifies a callback. Main schedules periodic AI analysis and retention. Notifications can reach Telegram, Slack and Discord. DigitalOcean operations are behind an adapter with dry-run configuration. See the portfolio architecture diagram for boundaries.

```mermaid
flowchart LR
    A[psutil host samples] --> B[Buffered summaries]
    B --> C[(SQLite history)]
    B --> D[Threshold and debounce policy]
    C --> E[AI advisory context]
    E --> F[Provider response validation]
    D --> G[Notification and operator review]
    F --> G
    G --> H[Cloud action boundary]
    C --> I[Flask API / dashboard]
```

## Technology and implementation guide

| Area | Technologies | Engineering responsibility of the component |
| --- | --- | --- |
| Collection | Python, psutil, threads | Sample host resources, buffer observations and emit summaries |
| Policy | Python | Classify load and require consecutive states before a decision signal |
| Persistence | SQLite | Store observations, rollups, events and server metadata |
| Statistical analysis | pandas, NumPy | Convert history into dataframes and calculate trends/statistical summaries |
| Advisory | HTTP model-provider APIs | Construct context, request structured advice and handle failures |
| Backend interface | Flask | Serve metric/event data and operator views |
| Frontend | React, Vite, Recharts | Render cards, time-series charts and event views |
| Integration | Notification adapters, DigitalOcean adapter | Deliver recommendations and isolate cloud action handling |
| Validation | pytest, mocks, temporary databases | Check behavior without operating live providers |

Component responsibilities describe the code; they are not personal ownership assignments. [Read the detailed component walkthroughs](index.md#technical-work-component-by-component).

## Implementation and decision review

A shared lock protects latest-summary access. Fixed thresholds make critical decisions inspectable; debounce delays action until a run of similar observations. Scale-in checks CPU after the high CPU/RAM branch; it does not require low RAM in the current source. This asymmetry deserves explicit policy tests. The React dashboard starts with generated values and falls back when API access fails; At the audited baseline, Flask also seeds empty storage. Post-internship maintenance now requires explicit `DASHBOARD_DEMO_MODE=True` for that write; default dashboard reads leave storage untouched. Thus visible charts are not evidence of observed host behavior.

## Experimental setup and evaluation

No historical benchmark environment, repetitions or raw performance data were supplied. The new offline experiment reconstructs the policy with synthetic uniformly distributed inputs. It times individual Python calls and records all samples. It cannot evaluate LLM inference, real cloud resizing, cost or workload reliability. See `benchmarks/methodology.md`.

Define linear-interpolated latency quantile at rank `(n-1)q`; throughput is `N / elapsed_seconds`. A latency reduction requires a positive baseline and matched conditions: `100(B-N)/B`. No improvement is claimed here. Correctness checks cover policy transitions, metadata integrity and formula edge cases.

## Results and visualizations

Production metrics: Not measured. Historical test counts conflict across documents and are unverified. New synthetic results are raw review artifacts, plotted separately; no causal or internship claim follows. Current test execution status belongs in the generated verification record.

## Tradeoffs and limitations

SQLite lowers operational complexity but requires contention and retention testing. Hourly analysis limits request volume but may overlook fast changes. Thresholds are auditable but workload-specific. External model output may be malformed or unavailable. Human approval introduces latency and does not by itself prove correct authorization. Existing tests mock integrations; they cannot establish cloud safety or real API availability.

## Reproducibility and future improvements

Run portfolio checks and the offline experiment without application credentials. Isolate synthetic data, establish an explicit decision schema across adapters, test approval replay/authorization, measure a real representative workload, and document deployment boundaries before any production claim. Do not operate the original service against paid providers as a documentation build step.

## References, attribution and evidence

Official psutil API documentation: https://psutil.readthedocs.io/stable/index.html
SQLite WAL documentation: https://www.sqlite.org/wal.html
Flask deployment documentation: https://flask.palletsprojects.com/en/stable/deploying/

E01: `3bd6e07525118083f0b5f864ba4c29cb3460dc3d`. E02: `e38b8e4367f62ed832cd0e4424b69d890f46a9d2`. Both snapshots have Mustafa Git author metadata. Individual design reasoning and Alperen's role remain pending. This report is a retrospective source analysis prepared with automation, not an author-attested internship research paper.
