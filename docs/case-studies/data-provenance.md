# Separating a convincing demo from observed evidence

## Engineering question

Can an interface remain useful for demonstration without allowing generated values to become apparent operational evidence?

SmartScale offers a concrete source-review example: the React interface uses generated initial/fallback values, while the audited Flask snapshot seeds empty storage. Without clear provenance boundaries, screenshots and charts can look like measured operations even when no host history is available.

## The source-level risk

```mermaid
flowchart TB
  A[Observed telemetry] --> B[(Operational observations)]
  C[Synthetic React fallback] --> D[Dashboard presentation]
  B --> D
  E[Historical Flask empty-store seed] -. synthetic rows .-> B
  F[Later default-off demo flag] --> E
```

The dashed edge illustrates the risk present in the historical snapshot. The later flag changes Flask behavior, not the provenance of every value in the whole application.

## Before and after the independent maintenance

| Boundary | Audited snapshot | Later independent change | Remaining limitation |
| --- | --- | --- | --- |
| Empty Flask dashboard read | Could seed synthetic rows | Seeding requires explicit demo opt-in | Demo mode still needs isolated storage |
| Default demo configuration | No explicit opt-in at the read boundary | `DASHBOARD_DEMO_MODE=False` | Configuration alone does not label every downstream row |
| React initialization/fallback | Generated values | No claim of a complete rewrite | Synthetic UI values remain present |
| Interpretation of charts | Origin must be established separately | Portfolio explicitly excludes seed values from impact claims | Existing operational history still requires disclosure review |

The change was made after the selected internship reporting period. It is documented as independent maintenance with unconfirmed human ownership, not as a retroactive personal internship accomplishment.

## Why a read-side write matters

A user opening an empty dashboard expects an observation of current state. A read that populates storage can change the very state being observed. The same stored rows may later be queried by analysis or exported for a report, so the provenance boundary extends beyond interface labeling.

Explicit opt-in makes the behavior visible at configuration level. A more complete design would isolate synthetic storage, retain origin metadata on each observation and carry that origin through APIs and reports. This archive does not claim those additional controls have been implemented.

## Verification that exists

The original dashboard test expected an empty-database state. Initial local validation exposed its conflict with automatic seeding. Independent maintenance made default dashboard reads leave storage empty, and an added opt-in test checks that demo mode can still populate an isolated test database.

These checks use Flask's test client and temporary storage. They support the exercised default/opt-in behavior, not the absence of every data-contamination path. The React fallback remains a separately identified boundary.

## Measuring the right outcome

The defensible result is behavioral: default dashboard reads do not seed synthetic rows in the tested path. There is no measured claim of increased reliability, a percentage improvement, reduced cloud cost or historical production impact.

For a broader evaluation, trace an origin-tagged synthetic row through persistence, API responses and exports. Test that operational reports cannot silently include it. Evaluate migration of existing mixed-origin records separately from the policy for new records.

## Reviewer checklist

1. Confirm the default flag and read path in `config.py` and `dashboard/app.py`.
2. Inspect the empty-database and explicit-opt-in tests.
3. Inspect the independent React initialization/fallback path.
4. Distinguish historical source, later fixes and the date of every execution record.
5. Confirm that no synthetic chart value is used as a production impact metric.

## Attribution and source trail

Evidence: E02, the independent-maintenance manifest and timestamped local verification records. Personal implementation credit requires contributor confirmation.

- Source paths: `smartscale/config.py`, `smartscale/dashboard/app.py`, `smartscale/dashboard-ui/src/App.jsx`
- Exercised behavior: `smartscale/tests/test_dashboard.py`
- [Impact evidence](../impact.md) · [Monthly reporting scope](../monthly-review.md)
