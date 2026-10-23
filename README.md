# SmartScale | AI Infrastructure Engineering Portfolio

**Program context: Microsoft Türkiye · AI Innovators Internship Program, Summer 2026.** User-supplied completion certificates are dated **17 August 2026** and are available in [Certificates](docs/certificates.md). The images have been visually inspected; issuer authentication, formal employment titles and individual start/end dates have not been independently verified. Independently authored portfolio.

A resource-scaling advisory system connecting **host telemetry, deterministic policy, model recommendations and operator review**. This archive examines the implementation, explains its engineering tradeoffs and provides an offline reproduction path.

The default website is a shared archive for **Alperen Sümeroğlu and Mustafa**, with separate contributor views in the daily reports. Optional individual exports preserve the same source provenance and attribution boundaries. [Build the shared or individual editions](docs/personal-editions.md).

Intended contributors: **Alperen Sümeroğlu & Mustafa Şenoğlu**. Display spelling was confirmed by the user; individual responsibilities and GitHub account identification remain under review.

> Both contributors approved publication of this static portfolio on 23 October 2026. Program participation and certificate identities were confirmed by the contributors; issuer authentication, individual internship dates and module-level ownership have not been independently verified. No official endorsement or measured production improvement is claimed.

[Technical work](docs/index.md) · [Daily journal](docs/timeline.md) · [Project report](docs/project.md)

## Technologies and project interface

**Python · psutil · SQLite · Flask · React · Vite · Recharts · pandas / NumPy · pytest · HTTP provider APIs**

![SmartScale interface: local synthetic demonstration](docs/assets/dashboard-demo.jpg)

*English documentation rendering of the original project interface, 22 October 2026. Synthetic values; no measured deployment results. [Visual provenance](docs/screenshots.md).*

The technical portfolio explains six concrete areas: telemetry collection, threshold/debounce decisions, metric history, AI recommendation integration, operator dashboards, and notifications/cloud actions. Each walkthrough connects implementation, engineering reasoning, output and validation to source files.

## One-month engineering journal

**Reporting period: 29 June–28 July 2026 · 30 calendar days · English throughout.** This is the requested archive scope; each contributor’s employment dates still require separate verification.

[Open the reporting calendar](docs/timeline.md) · [Read the monthly review](docs/monthly-review.md)

| Review interval | Focus | Daily entry point |
| --- | --- | --- |
| Week 01 · 29 June–5 July | System scope, configuration, telemetry and policy | [Day 01](docs/days/2026-06-29.md) |
| Week 02 · 6–12 July | Persistence, retention and scheduling | [Day 08](docs/days/2026-07-06.md) |
| Week 03 · 13–19 July | AI advisory, failure handling and notifications | [Day 15](docs/days/2026-07-13.md) |
| Week 04 · 20–26 July | Action safety, dashboards, provenance and evaluation | [Day 22](docs/days/2026-07-20.md) |
| Closeout · 27–28 July | Contributions, monthly synthesis and publication readiness | [Day 30](docs/days/2026-07-28.md) |

Every date has a dedicated page with source material, a validation agenda, decision/evidence requirements, contribution status and impact boundaries. Technical review themes are editorial agendas prepared after the period; they are not historical accomplishments. No dated activity record has yet been supplied inside this exact window. The 22 June and 30 July commits remain supporting snapshots outside the period, and October maintenance remains post-internship.

The interactive calendar runs in MkDocs; the same daily pages are directly clickable on GitHub.

## Evaluate the engineering

Start with the [project brief](docs/project-brief.md), then inspect three source-linked case studies:

1. [From telemetry to a deterministic decision](docs/case-studies/telemetry-policy.md): sampling semantics, debounce and the policy/action vocabulary boundary.
2. [Keeping model advice behind explicit boundaries](docs/case-studies/advisory-boundaries.md): provider failures, recommendation contracts and consequential actions.
3. [Separating a demo from observed evidence](docs/case-studies/data-provenance.md): synthetic fallback, read-side writes and isolated validation.

The [validation map](docs/validation.md) connects each engineering question to source, tests and limitations. The [reuse guide](docs/reuse.md) and portable archive generator support another internship without copying this project's claims.

## Start here

- [Existing work audit, evidence mapping and backlog](docs/audit.md)
- [SmartScale engineering report](projects/backend-infrastructure/README.md)
- [Alperen's evidence profile](contributors/alperen/README.md) · [Mustafa's evidence profile](contributors/mustafa/README.md)
- [Retrospective timeline](joint-work/collaboration-timeline.md) · [Attribution and impact](reports/impact-analysis/README.md)
- [Joint report source](reports/joint-final-report/report.md) · [Reproducibility](benchmarks/methodology.md)
- [Collaboration instructions](CONTRIBUTING.md) · [Publication safeguards](SECURITY.md)

## What the archive establishes

Existing Python source implements host telemetry collection, threshold/debounce decisions, SQLite retention, provider-based AI recommendations, notifications and a Flask dashboard. A React dashboard includes synthetic fallback data. Two historical commits establish repository snapshots; deployment, performance gains, internship duties and shared ownership remain unverified.

No daily work calendar has been invented. No synthetic dashboard value is treated as a measurement. New experiments are dated post-internship reconstructions and have unknown human ownership until reviewed.

## Reproduce locally

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-portfolio.txt
python scripts/validate_evidence.py
python -m unittest discover -s tests -v
python scripts/run_benchmark.py
python scripts/generate_metrics.py
python scripts/generate_reports.py
python scripts/build_site.py
```

Use `python scripts/verify.py` to run the complete local pipeline and refresh its machine-readable verification record.

Draft PDFs are local review artifacts. `python scripts/validate_evidence.py --publication` intentionally fails while review is incomplete. The publication workflow does not run on pushes.

The original application is in `smartscale/`; it may contact paid AI and cloud providers. The portfolio experiment is offline and does not import or start the application. No license is granted for rights-pending legacy material.
