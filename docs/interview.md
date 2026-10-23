# Technical interview preparation

Use the source and evidence trail to support an engineering discussion. Distinguish “the repository implements” from “I implemented”; the latter requires your own responsibility evidence.

## 1. Explain the system in ninety seconds

Start with the operator's problem: interpreting host resource pressure before a consequential capacity change. Trace collection → summary → deterministic policy/history → optional AI advisory → notification/approval → cloud adapter. Name one boundary where data meaning can be lost and one where a side effect must be controlled.

A strong explanation includes what the current source demonstrates and what was not evaluated: deployment, workload effectiveness and measured cost improvement remain unverified.

## 2. Why use deterministic policy alongside model advice?

The fixed policy is inspectable and can produce a signal without a model request. Model advisory consumes a broader context but introduces provider availability, malformed output and semantic validation boundaries. The source does not establish that a hybrid design performs better; discuss the differing failure modes rather than claiming an unmeasured advantage.

Follow-up: identify the `scale_out` / `scale_in` versus `scale_up` / `scale_down` vocabulary mismatch and explain where an explicit mapping or rejection contract belongs.

## 3. What does debounce actually guarantee?

It constrains a signal to a consecutive sequence of matching states. It does not guarantee that the state is correct, that an alert is useful or that a capacity change is justified. Explain a high–normal–high sequence and distinguish logical response delay from function execution latency.

Use the [policy case study](case-studies/telemetry-policy.md) for deterministic examples with clearly illustrative inputs.

## 4. What makes a model response safe to consume?

Parsing is one boundary; schema/value checks are another. An accepted action vocabulary, confidence category and available plan do not establish that an action is appropriate. Also inspect numeric edge cases and authorization separately. Never equate a model confidence field with a calibrated probability of correctness.

## 5. How should failures remain observable?

Separate local throttling, provider failure, invalid output and successful no-action advice. Fallback defines a response path but can conceal the cause unless diagnostics and events retain it. Discuss the later rate-limit diagnostic improvement with its actual maintenance date.

## 6. Why does a dashboard read-side write matter?

Automatic seeding changes the storage being observed. Generated values can later enter an analysis or export, so the risk extends beyond the screenshot. Explain the later default-off Flask demo flag, the isolated tests and the remaining React fallback. Do not claim complete provenance isolation.

## 7. What would production evaluation require?

Define a representative workload and the outcome of interest before selecting metrics. For service performance, separate end-to-end latency, policy-call time and provider time. For decision quality, define false positives, missed pressure and decision delay. For cost, retain actual billing or an explicitly justified model. Preserve raw outputs, hardware, versions, conditions, repetitions and limitations.

## 8. What do the tests establish?

A pass establishes that specific assertions held under a particular execution environment. Mocks do not establish live provider behavior; a synthetic policy benchmark is not network RPS. Explain the equivalence test's scope and why a test count is not a production-reliability percentage.

## 9. What did you personally contribute?

Answer with a specific module/change, responsibility basis, source reference and original outcome. If the current record does not establish your role, say so and provide your own non-sensitive source notes for review. Avoid inferring sole implementation from a Git author line or shared work from two names on a repository.

## 10. What would you improve first?

Select a verifiable boundary rather than listing fashionable tools. Good source-grounded candidates include a common action schema, approval identity/expiry/idempotency checks, isolated synthetic storage, retention integrity tests and representative policy evaluation. Describe how you would test the change and which uncertainty it would resolve.

[Project brief](project-brief.md) · [Case studies](case-studies/advisory-boundaries.md) · [Validation map](validation.md)
