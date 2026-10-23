# AI Engineering Internship: Technical Work, Research, and Engineering Impact

> DRAFT - NOT CLEARED FOR PUBLICATION

## 1. Cover and author information

Intended contributors: Alperen Sümeroğlu and Mustafa Senoglu. Mustafa's name is sourced from Git metadata; spelling and GitHub account require confirmation. Independently authored archive. DRAFT - NOT CLEARED FOR PUBLICATION. Revised 22 October 2026. Reporting window: 29 June–28 July 2026, inclusive (30 calendar days).

## 2. Executive summary

SmartScale is an existing resource-scaling advisory codebase with telemetry collection, SQLite storage, AI-provider requests, notifications and Flask/React dashboards. Two source snapshots are available. No supplied record verifies individual internship affiliation, production deployment or measured improvement. This report documents source evidence and its limits rather than asserting missing accomplishments.

## 3. Internship context and scope

The requested reporting window is 29 June–28 July 2026, inclusive. Microsoft Türkiye / AI Innovation affiliation and each contributor’s actual employment dates remain pending separate confirmation. A user-selected archive window is not an employment attestation. This is not an official Microsoft report. No non-public company architecture, customer dataset or internal workload is included as evidence. The original repository remains rights-pending.

## 4. Engineering objectives

Source-level objective: summarize VPS resource observations and provide scaling advice. Portfolio objective: connect artifacts to claims, preserve unknown attribution, create offline reproduction tooling and prevent unsupported metrics from appearing as verified results. These portfolio objectives were reconstructed after the requested internship period.

## 5. Technical environment

Existing source uses Python, psutil, Flask, SQLite, requests, schedule, python-telegram-bot, pandas and NumPy, with React/Vite UI assets. Provider adapters reference Groq, OpenAI and Anthropic; these references do not establish real service usage. Historical hardware, dependency resolution and deployment configuration are not measured. New experiment provenance records its actual local interpreter and platform.

## 6. Project overview

The collector samples host resource data, builds summaries and persists records. Main schedules hourly advisory analysis and nightly retention. Notification adapters communicate recommendations, while a DigitalOcean adapter represents consequential operations. Current source and older README descriptions differ. The current threshold/debounce implementation is the basis of this review, not the older z-score description.

## 7. Weekly activity timeline

E01: 22 June 2026 initial source commit. E02: 30 July 2026 revised dashboard and scaling source. Both name Mustafa as Git author. These are snapshot dates, not daily attendance records. Both commits fall outside the selected 29 June–28 July window. Thirty date pages and five weekly reviews organize an editorial source-review agenda, revised 22 October. No dated activity inside this exact window is established, and no personal learning progression is inferred.

## 8. System architecture

Collector -> policy and SQLite -> latest-summary lock -> scheduler -> AI advisory -> notifications -> approval path -> cloud adapter. SQLite also serves the Flask dashboard and retention job. React includes synthetic fallback values; Flask seeded empty storage at the audited baseline; post-internship maintenance now makes that write opt-in, with a false default. Figure 1 presents these source-level components. It is not a production infrastructure diagram.

## 9. Research and engineering methodology

Use source hashes and Git snapshots for artifact identity. Keep internship activity, public reconstruction, post-internship experiment, reflection and pending verification distinct. Compare implementation behavior with official API documentation [1-3]. A passing unit test validates a specified behavior under test conditions, not universal reliability or production readiness.

## 10. Individual contributions

Historical baseline: Mustafa has two authored commits and Alperen has zero, based on Git metadata. This says nothing about total engineering effort. Alperen's local configuration identifies his name and username. Task ownership, reviews, PRs and personal responsibility remain pending. No new generated artifact is committed under either person's identity by this automation.

## 11. Collaborative engineering work

No supplied review, meeting, assignment or coauthorship record supports a shared task allocation. Shared design reasoning and integration responsibility remain unknown. The collaboration process now defines separate branches, cross-review and evidence fields, but it must not be presented as a process already followed during the internship.

## 12. Experiments and benchmarks

The new offline reconstruction generates seeded synthetic CPU/RAM inputs and measures Python threshold/debounce calls. It never contacts cloud or model providers. All timings, configuration, workload hash, platform, revision, dirty flag and source hash are exported. This is a reproducible post-internship experiment; raw measurements remain unverified and are not production inference benchmarks.

## 13. Performance and impact analysis

Latency, throughput, tokens per second, cold start, resource efficiency, cost savings and real service success rate for SmartScale are Not measured. Table 1 distinguishes metric availability. Historical documents make conflicting test-count claims. The independent synthetic plot illustrates local policy call timing only. A reduction uses 100*(baseline-new)/baseline with a finite positive baseline, matched conditions and explicit uncertainty. No improvement percentage is asserted.

## 14. Challenges and lessons from source review

Observed review challenges include documentation drift, mock-versus-real data ambiguity, provider failure boundaries and incomplete attribution. These are reviewer findings, not personal memories. Decisions worth validating include scale-in's CPU-only condition, action vocabulary across modules, authorization replay protection and SQLite contention under retention and reads.

## 15. Final outcomes

Available outcomes are an inspectable source archive and post-internship evidence/reproduction infrastructure. Independent maintenance makes demo seeding opt-in, clarifies rate-limit fallback diagnostics and aligns translation-stale assertions. An equivalence test checks the reconstructed policy against the actual source. These are not internship accomplishments. Production deployment, internship impact and individual responsibilities remain unverified. Local build/test outcomes are recorded separately in reports/generated/verification.md so this source does not hard-code a test success claim.

## 16. Personal engineering reflections

No first-person reflection is manufactured. Each contributor should provide a decision they personally made, alternatives, supporting evidence and a lesson. Reflection review prompts are kept in contributor directories. A truthful interview should explicitly acknowledge unknown ownership and distinguish later analysis from internship work.

## 17. Future work

Confirm individual internship dates and affiliation through non-sensitive attestations. Verify Mustafa's account, rights and original asset provenance. Review tracked operational files and history before a sanitized export. Isolate demo data, run real representative workloads, record hardware/repetitions and obtain author-approved task ownership before making career impact claims.

## 18. Bibliography

[1] psutil project, psutil documentation: https://psutil.readthedocs.io/stable/index.html . [2] SQLite, Write-Ahead Logging: https://www.sqlite.org/wal.html . [3] Pallets, Deploying to Production: https://flask.palletsprojects.com/en/stable/deploying/ . Official technology references; accessed 21 October 2026. These do not verify internship affiliation.

## 19. Appendices and artifact index

Primary artifacts: evidence/source-inventory.json; evidence/activity-manifest.yaml; evidence/contribution-manifest.yaml; evidence/publication-review.yaml; projects/backend-infrastructure/README.md; benchmarks/methodology.md; benchmarks/raw-results/policy.json; reports/generated/metrics.json; reports/generated/verification.md. Reporting scope: evidence/reporting-period.json. Editorial agenda: evidence/review-agenda.json. Monthly synthesis: docs/monthly-review.md. Daily index: docs/timeline.md. Source baseline: e38b8e4367f62ed832cd0e4424b69d890f46a9d2. Original remote: https://github.com/MicrosoftAinnavators/AI-Powered-Resource-Scaling-Advisor . Linking this remote is not evidence of endorsement or current public accessibility.
