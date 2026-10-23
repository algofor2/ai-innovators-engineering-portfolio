# Keeping model advice behind explicit boundaries

## Engineering question

How can an application consume model advice while preserving a separate decision, authorization and infrastructure-action boundary?

SmartScale's source contains provider adapters, response parsing and validation, retries, notification delivery and a Telegram approval path. The useful engineering story is the interface between these components. Their presence is not evidence that the entire flow was deployed safely.

## Follow one advisory request

```mermaid
sequenceDiagram
  participant S as Scheduled analysis
  participant A as AI client
  participant P as Provider adapter
  participant N as Notification layer
  participant O as Operator callback
  participant V as Action adapter
  S->>A: Latest metrics summary
  A->>A: Local rate-limit check
  A->>P: Provider-specific request
  P-->>A: Raw response or failure
  A->>A: Parse, validate, retry or fallback
  A->>N: Recommendation object
  N-->>O: Approval/rejection interface
  O->>V: Requested action and plan
```

This is a source-level sequence, not a recording of a live provider interaction.

## Contracts before confidence

The provider layer handles different request and response envelopes. A model's valid JSON output is not automatically a valid scaling recommendation; required fields, supported actions and allowed value ranges need their own checks. A confidence label is a model output field, not a calibrated probability that an infrastructure action is correct.

The prompt builder incorporates current metric fields, available plan information, recent events and available historical summaries. That can improve contextual completeness at the input boundary, but decision quality still requires evaluation. Plan prices in configuration and model-produced cost statements are not substantiated infrastructure savings.

## Failure taxonomy

| Failure boundary | Observable behavior to inspect | What it does not prove |
| --- | --- | --- |
| Local throttling | A recommendation request may be skipped before dispatch | Provider capacity or model availability |
| Provider HTTP/network failure | Retry and fallback paths | Eventual success under real load |
| Response parsing | JSON parsing can reject unusable output | Semantic correctness of accepted fields |
| Response validation | Recommendation shape and supported values are checked | Correct authorization or workload suitability |
| Notification transport | Adapters expose success/error paths | Operator receipt or approval authenticity |
| Approval callback | Requested action is forwarded to an action adapter | Replay protection, identity checks or exactly-once execution |

A no-action result should distinguish “the model recommended no change” from “advice could not be obtained.” Later maintenance clarifies the local rate-limit fallback reason; that change retains its October date.

## Consequential action boundary

The vertical action adapter accepts supported actions, requires a recommended plan for scaling and branches into dry-run or live behavior. The live path represents shutdown, resize and power-on operations. A human-facing approval button and a dry-run default are useful boundaries, but neither alone establishes that callbacks are authorized, recommendations expire or repeated approval is harmless.

Review the actual callback implementation for identity binding, pending-state lifecycle, expiry and duplicate requests. These are verification questions, not claims that every listed control exists.

## Engineering tradeoffs

Retries increase tolerance to some transient failures while extending response time and possibly consuming more quota. Local rate limiting reduces dispatch volume but can reduce advisory availability. Fallback keeps the application path defined but must remain observably distinct from successful analysis.

A single recommendation schema would make the deterministic policy, model advice, notification formatting and action adapter easier to compose. Action vocabulary and side-effect idempotency should be explicit integration contracts before live operation is considered.

## Existing and missing validation

Existing mocked tests exercise provider errors, fallback behavior, notification interfaces and provider actions. They do not establish real provider latency, live cloud safety, authorization correctness or business benefit. The documentation build does not contact providers.

A stronger isolated test plan would use an injected clock, a fake transport, repeated callback events and explicit recommendation identifiers. A real workload study would additionally preserve request traces, environment details and cost provenance.

## Attribution and source trail

This is a post-period technical analysis of E01/E02 source material. No individual design responsibility is assigned without an attestation.

- Provider and response boundary: `smartscale/analyzer/ai_client.py`
- Approval handling: `smartscale/notifier/telegram_bot.py`
- Consequential operations: `smartscale/actions/vps_provider.py`
- [System architecture](../architecture.md) · [Validation boundaries](../validation.md)
