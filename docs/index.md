---
hide:
  - toc
---
# Technical work

<section class="work-hero"><p class="portfolio-eyebrow">ALPEREN &amp; MUSTAFA · ENGINEERING PORTFOLIO</p><p class="internship-context">Microsoft Türkiye · AI Innovators Internship Program</p><p class="context-status">Certificate images supplied · Independent portfolio</p><h2>SmartScale</h2><p class="portfolio-lead">From host telemetry to resource-scaling recommendations.</p><p>A technical walkthrough of the project: the technologies, implementation details, engineering choices and operator interface.</p><div class="portfolio-actions"><a class="primary" href="timeline/">Open the daily journal →</a><a href="project/">Read the project report</a><a href="certificates/">Certificates &amp; documents</a></div></section>

**Program:** AI Innovators Internship Program · Summer 2026. Supplied certificates are dated **17 August 2026**. [View both completion certificates](certificates.md). The journal dates define a selected reporting window; the certificates do not specify individual start/end dates or a formal employment title.

## Technologies in the repository

<div class="technology-list"><span>Python</span><span>psutil</span><span>SQLite</span><span>Flask</span><span>React</span><span>Vite</span><span>Recharts</span><span>pandas / NumPy</span><span>HTTP model APIs</span><span>pytest</span><span>DigitalOcean adapter</span></div>

Python handles collection, policy and orchestration. SQLite keeps metric and event history. Flask exposes the backend interface; React and Recharts provide a separate dashboard implementation. pandas and NumPy support the trend-analysis module. Provider and notification adapters connect the service to external APIs.

## The project on screen

![SmartScale dashboard rendered from the original Flask template using synthetic metrics](assets/dashboard-demo.jpg)

*Original project interface, rendered locally on 22 October 2026 with synthetic metrics. Values and events illustrate the UI; they are not measured deployment results. [Screenshot provenance](screenshots.md).*

## Technical work, component by component

<div class="work-grid"><a class="work-tile" href="#telemetry"><small>Python · psutil · threading</small><h3>Host telemetry and buffered collection</h3><p>A resource decision needs a useful observation window rather than an isolated CPU reading.</p><span>Explore implementation ↓</span></a>
<a class="work-tile" href="#policy"><small>Python · deterministic state machine</small><h3>Threshold decisions and debounce</h3><p>A temporary spike should not immediately become a capacity-change request.</p><span>Explore implementation ↓</span></a>
<a class="work-tile" href="#storage"><small>SQLite · SQL · Python</small><h3>Metric history, aggregation and retention</h3><p>Telemetry needs both recent detail and longer-term summaries without unlimited raw-history growth.</p><span>Explore implementation ↓</span></a>
<a class="work-tile" href="#advisory"><small>HTTP APIs · Groq / OpenAI / Anthropic</small><h3>AI recommendation integration</h3><p>A model recommendation must fit a system contract even when its provider is unavailable or returns malformed output.</p><span>Explore implementation ↓</span></a>
<a class="work-tile" href="#dashboard"><small>Flask · React · Vite · Recharts</small><h3>Operator dashboard and API</h3><p>Operators need to connect resource charts with events and recommendations in one view.</p><span>Explore implementation ↓</span></a>
<a class="work-tile" href="#integration"><small>Telegram · Slack · Discord · DigitalOcean</small><h3>Notifications and cloud action boundary</h3><p>Recommendations need a delivery channel and a clear boundary before consequential infrastructure operations.</p><span>Explore implementation ↓</span></a></div>


## Host telemetry and buffered collection {: #telemetry }

**Python · psutil · threading**

The collector samples CPU, memory, disk and network activity, buffers observations and produces a summary when the configured flush count is reached. The summary includes average and maximum usage and the latest top-process information. A callback connects collection to the rest of the service.

**Engineering reasoning.** Buffering separates sampling frequency from database writes and downstream analysis. Shared summary access needs synchronization because collection runs in a background thread.

**Technical output.** A structured host-resource summary that can be persisted and inspected.

**Validation approach.** Check empty buffers, aggregate values, callback behavior and start/stop lifecycle. Source tests: `smartscale/tests/test_metrics_collector.py`.

<details><summary>Source files</summary><p>smartscale/collector/metrics_collector.py</p></details>

## Threshold decisions and debounce {: #policy }

**Python · deterministic state machine**

check_thresholds classifies observations as high, low or normal. High CPU or high RAM takes priority. Low CPU is considered only after that branch. get_action_required inspects the last configured number of classifications and emits scale_out, scale_in or no_action.

**Engineering reasoning.** Consecutive observations make the trigger explainable. The scale-in branch checks CPU rather than requiring both CPU and RAM to be low; that asymmetry must remain visible in tests and documentation.

**Technical output.** An inspectable decision signal with explicit waiting behavior; no measured reduction in incidents is asserted.

**Validation approach.** Exercise exact threshold boundaries, insufficient history, mixed states and sustained high/low observations. Source tests: `smartscale/tests/test_noise_filter.py`.

<details><summary>Source files</summary><p>smartscale/collector/noise_filter.py</p></details>

## Metric history, aggregation and retention {: #storage }

**SQLite · SQL · Python**

The database layer stores raw observations, hourly and daily summaries, events and server metadata. Dedicated read functions feed the dashboard and advisory context. Retention routines manage the lifecycle of historical records.

**Engineering reasoning.** A local relational store keeps deployment simple. Time-window boundaries, transaction behavior and server filtering matter when summaries and charts are compared.

**Technical output.** Queryable metric and event history supporting the dashboard and model context.

**Validation approach.** Use an isolated temporary database to check insertion, time filtering, aggregation and retention. Source tests: `smartscale/tests/test_db_manager.py`.

<details><summary>Source files</summary><p>smartscale/database/db_manager.py</p></details>

## AI recommendation integration {: #advisory }

**HTTP APIs · Groq / OpenAI / Anthropic**

The prompt layer builds context from resource history, recent events and configured plans. The client selects a provider, applies local request controls and validates the returned recommendation fields. Failure and fallback paths keep provider errors distinct from valid advice.

**Engineering reasoning.** Generated text needs parsing and validation before downstream use. A confidence field is a provider output, not an independently calibrated probability of correctness.

**Technical output.** A structured recommendation boundary that can be tested without calling a paid service.

**Validation approach.** Mock HTTP outcomes, malformed responses, throttling and fallback paths. Source tests: `smartscale/tests/test_integration.py`.

<details><summary>Source files</summary><p>smartscale/analyzer/ai_client.py, smartscale/analyzer/prompts.py</p></details>

## Operator dashboard and API {: #dashboard }

**Flask · React · Vite · Recharts**

The Flask implementation renders recent metrics and events and exposes JSON endpoints. The separate React interface uses reusable cards and Recharts time-series plots, polls metrics and events, and has an explicit demo fallback when API data is unavailable.

**Engineering reasoning.** The repository contains two presentation implementations. Generated demo values must remain identifiable; a realistic chart is not a record of a live deployment.

**Technical output.** A visible interface for inspecting resource history, event severity and advisory context.

**Validation approach.** Check authenticated reads and JSON contracts using an isolated Flask test client; inspect React demo and API states separately. Source tests: `smartscale/tests/test_dashboard.py`.

<details><summary>Source files</summary><p>smartscale/dashboard/app.py, smartscale/dashboard/templates/index.html, smartscale/dashboard-ui/src/App.jsx</p></details>

## Notifications and cloud action boundary {: #integration }

**Telegram · Slack · Discord · DigitalOcean**

The orchestration layer coordinates collection, scheduled analysis and notifications. Notification adapters deliver messages; the DigitalOcean adapter represents vertical plan-change actions and supports dry-run configuration.

**Engineering reasoning.** The threshold policy uses scale_out/scale_in while the vertical adapter uses scale_up/scale_down. Integration needs an explicit mapping rather than treating these vocabularies as interchangeable.

**Technical output.** Separate components for observation, advice, delivery and action; live cloud execution is not demonstrated.

**Validation approach.** Mock notification delivery and cloud responses, including failures and dry-run paths. Source tests: `smartscale/tests/test_vps_provider.py`.

<details><summary>Source files</summary><p>smartscale/main.py, smartscale/actions/vps_provider.py</p></details>


## Daily reports and project narrative

The [daily journal](timeline.md) covers **29 June–28 July 2026**. Select a date to open its technical focus and source walkthrough. The [project report](project.md) connects the components into a complete system, including architecture, validation and limitations.

<details class="scope-note"><summary>Dates, authorship and publication status</summary><p>No contemporaneous activity records within the selected window were supplied. Calendar topics organize a later source review and do not establish daily accomplishments. Task ownership remains unverified at module level. Mustafa is named in historical Git authorship; the selected presenter is Alperen &amp; Mustafa. Presentation identity does not establish sole authorship or individual module ownership. Both contributors approved publication of this static portfolio on 23 October 2026. Program participation and certificate identities are contributor-confirmed; issuer authentication remains independently unverified.</p></details>

[Detailed policy analysis](case-studies/telemetry-policy.md) · [Contribution records](contributors.md) · [Evidence review](audit.md) · [Personal site editions](personal-editions.md) · [Reuse this format](reuse.md)
