# Tests & validation

**Executable checks, source contracts and reproducibility**

The test strategy separates application behavior from portfolio/report integrity. Application checks use mocks and temporary storage for selected integration paths; portfolio checks validate measurements, provenance, generated reports and documentation structure.

[System architecture](architecture.md) · [Daily technical notes](timeline.md)

A technical portfolio becomes useful when a reviewer can connect a claim to an artifact and understand what the artifact actually demonstrates.

## Test suite map

| Test area | Existing files | Behaviors covered by the definitions |
| --- | --- | --- |
| Configuration | `smartscale/tests/test_config.py` | Environment conversion, missing provider credentials, invalid settings and startup contracts |
| Resource collection | `smartscale/tests/test_metrics_collector.py` | Sample fields, mocked CPU/RAM, empty buffers, aggregation, callbacks and collector lifecycle |
| Decision policy | `smartscale/tests/test_noise_filter.py` | Threshold classifications and consecutive-state action behavior |
| Persistence | `smartscale/tests/test_db_manager.py` | Isolated database operations, metric/event records and retrieval |
| Notifications | `smartscale/tests/test_notifiers.py` | Adapter construction, formatting and mocked transport outcomes |
| Cloud actions | `smartscale/tests/test_vps_provider.py` | Dry-run paths, unsupported actions and mocked provider operations |
| Backend interface | `smartscale/tests/test_dashboard.py` | Flask requests, authentication, data responses and explicit demo seeding |
| Integration and failure boundaries | `smartscale/tests/test_integration.py`, `test_security.py` | Selected cross-component paths, validation and failure cases |
| Reconstruction equivalence | `smartscale/tests/test_portfolio_policy.py` | Offline policy behavior compared with the actual source over selected boundaries and seeded inputs |
| Measurements and reporting | `tests/test_portfolio.py` | Reduction/quantile edge cases, synthetic provenance, publication gates and PDF logic |
| Daily archive | `tests/test_journals.py`, `test_focused_portfolio.py` | Reporting dates, source paths, technical descriptions, personal-edition identity and navigation |
| Reusable archive | `tests/test_reusable_portfolio.py` | Independent project creation, evidence hashes, overwrite prevention and HTML escaping |

This table describes test definitions present in the repository. A test file is not proof that it passed historically. Execution results must retain their actual timestamp and environment.

## Example: collector contract

The collector suite includes concrete cases such as `test_returns_dict_with_expected_keys`, `test_empty_buffer_returns_none`, `test_multiple_samples_averages`, `test_callback_called_on_flush` and `test_db_inserted_on_flush`. These distinguish sample shape, aggregation, orchestration and persistence boundaries rather than treating the collector as a single opaque component.

The input is controlled or mocked host data. The expected outputs are dictionary fields, summary values, callback behavior and database interactions. These checks do not measure production host overhead or prove that every runtime race is absent.

## Claim-to-artifact map

| Engineering question | Source or check | Supported conclusion | Limit |
| --- | --- | --- | --- |
| Does the policy require consecutive matching states? | `smartscale/collector/noise_filter.py`, policy tests | Behavior under specified histories and thresholds | No real-workload effectiveness result |
| Does the independent reconstruction match the source? | `smartscale/tests/test_portfolio_policy.py` | Equivalence over boundary cases and a seeded sequence under stated settings | No universal proof or production benchmark |
| Do default Flask dashboard reads seed demo rows? | `smartscale/tests/test_dashboard.py` | The exercised default/opt-in paths under isolated test storage | React fallback remains a separate boundary |
| Are malformed or unavailable AI responses handled? | `smartscale/tests/test_security.py`, AI client | Specified parsing, validation, retry and fallback behavior | Real provider availability and authorization are not established |
| Can the experiment be repeated? | `scripts/run_benchmark.py`, raw JSON/CSV | Seeded synthetic inputs, sampled call timings and environment provenance | Not service RPS, LLM inference or a matched improvement study |
| Can missing evidence pass as a verified metric? | `scripts/validate_evidence.py`, portfolio tests | Structural requirements and formula constraints are enforced | Arbitrary narrative still needs human review |
| Can the reporting window silently become a fake daily history? | `tests/test_journals.py`, daily manifest checks | Exact period coverage and separation of agendas from dated activities | Attendance and personal work still require original records |

## Reproduce the portfolio layer

```sh
python -m pip install -r requirements-portfolio.txt
python scripts/validate_evidence.py
python -m pytest tests -q
python scripts/run_benchmark.py
python scripts/generate_metrics.py
python scripts/build_site.py
```

The portfolio command uses pytest so both function-based tests and unittest classes are collected. The experiment is offline. The site build does not start the application or contact model/cloud providers.

## Reproduce application tests separately

```sh
python -m pip install -r smartscale/requirements.txt -r smartscale/requirements-dev.txt
cd smartscale
python -m pytest tests -q
```

The supplied tests use mocks and temporary data for exercised integration paths. Do not translate a test pass rate into a universal reliability claim. Review the original source and runtime configuration before running the application itself.

## Reading the execution history

`reports/generated/verification.json` retains its original local execution timestamp and environment. The monthly-journal record documents a later documentation-focused check. A new test suite can grow while an older record remains a truthful snapshot of a previous run.

Results generated after the internship period remain post-internship evidence. The static site does not pretend that an earlier local run is a current GitHub Actions status.

## What has not been demonstrated

Production latency or cost improvement, live-provider behavior, cloud operation safety, approval replay protection, representative forecasting accuracy and individual task ownership have not been established by the supplied records. These are specific evaluation gaps, not claims that the system necessarily fails those properties.

[Inspect the case studies](case-studies/telemetry-policy.md) · [Review impact evidence](impact.md) · [Read the evidence audit](audit.md)
