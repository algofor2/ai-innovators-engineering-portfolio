# SmartScale

A source-level resource-monitoring and scaling-advisory application. This is historical project material under rights and disclosure review; deployment readiness, individual internship affiliation and performance improvement are unverified. See the [portfolio audit](../docs/audit.md).

## Components

- Python/psutil metric collection, buffering and resource summaries.
- Fixed CPU/RAM thresholds and consecutive-state debounce in the current policy.
- SQLite observations, events and retention aggregation.
- Scheduled AI advisory through provider adapters, with validation, retry and fallback paths.
- Telegram, Slack and Discord notification adapters.
- DigitalOcean action adapter with dry-run configuration.
- Flask API/HTML dashboard and a React/Vite interface with synthetic fallback values.

The separate trend-analysis module includes pandas-based historical analysis. Its existence does not demonstrate forecasting accuracy or live control of production infrastructure.

## Isolated development

```sh
cd smartscale
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
```

Configure only credentials for an authorized isolated environment. Keep `DO_DRY_RUN=True`. The application can contact paid model providers and consequential cloud APIs; documentation builds and the independent portfolio experiment do not start it.

## Validation

```sh
python -m pytest tests -q
```

Current local execution outcomes are recorded in [verification history](../reports/generated/verification.md). Test definitions and passing cases do not establish universal reliability, live-provider availability or production readiness. Historical test-count assertions are not used as verified results.

## Dashboard and provenance

The Flask dashboard exposes `/`, `/api/metrics`, `/api/events` and `/health`; review authentication and returned fields before any deployment. Historical Flask code seeded empty databases. Independent maintenance on 21 October 2026 made seeding opt-in with `DASHBOARD_DEMO_MODE=False` by default. Enable it only with isolated demo storage. React synthetic fallback is still present and must not be presented as host observations.

## Independent maintenance

Post-internship changes make Flask demo writes opt-in, clarify local rate-limit fallback reasons, align stale translated test assertions and compare the offline reconstruction against the source policy. These changes are not internship accomplishments. See the [one-month archive](../docs/timeline.md) for reporting-period boundaries and the [methodology](../benchmarks/methodology.md) for the independent experiment.
