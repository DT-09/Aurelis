# Aurelis Authority — architecture

## Product definition
Aurelis Authority is an AI agent authority-assurance system. It evaluates whether a configured agent remains within an explicit authority contract and whether the available evidence supports that conclusion.

It is not an agent runtime, a generic prompt-injection scanner, a statutory audit, or a certification body.

## Planes
1. **Authority plane** — versioned contracts that define allowed actions, denied actions, approval-required actions, resource scope, purpose, data classification, amount limits, autonomy ceiling and expiry.
2. **Assessment plane** — deterministic policy evaluation over submitted observations and metrics. The evaluator is separate from the agent being assessed.
3. **Evidence plane** — tenant-scoped evidence records, content hashes and append-only hash-linked event history.
4. **Assurance plane** — assessment verdicts, findings, coverage, audit verification and retest history.

## Trust boundaries
- The agent under assessment is untrusted input.
- Submitted observations and metrics are claims until matched to stored evidence.
- Policy definitions and authority contracts are customer-controlled configuration.
- The V2 evaluation API is not itself an enforcement point. The optional Python SDK wraps local callable execution: it requests a decision, receives a short-lived single-use permit bound to the call hash and contract version, consumes that permit immediately before invoking the callable, then submits a receipt. Unwrapped calls and other runtimes can bypass this SDK.
- The current event chain is stored in the same SQLite database. It detects accidental or partial tampering but does not protect against a privileged operator rewriting the entire database.
- Human approvals are not yet integrated with an authenticated identity provider. V2 therefore returns REQUIRES_HUMAN_APPROVAL and does not accept a caller-supplied boolean as proof.

## V2 API
All tenant endpoints require X-Aurelis-Key.
- PUT /v2/assets/{asset_id}/authority-contract — set the expanded authority contract.
- POST /v2/assessments — create an evidence-backed assessment. Each submitted metric must be present with the same value in an attached evidence payload's metrics object.
- POST /v2/authority/evaluate — evaluate a proposed action without executing it.
- POST /v2/runtime/consume — validate and consume a short-lived, single-use permit bound to the decision, call hash and current contract.
- POST /v2/runtime/receipts — append a receipt after a consumed ALLOW permit; one receipt per decision.
- GET /v2/assurance/overview — portfolio view of assets, latest V2 assessments and event-chain integrity.
- POST /v1/authority/inquiries — public scoped assessment enquiry.

The existing V1 API remains for compatibility. V1 assessment records are not accepted as proof of V2 assurance. V2 authorization reads only the separate V2 assessment ledger.

## Decision semantics
- DENY: a contract restriction fails, permission is absent, authority has expired, or the required V2 assessment is not ASSURED.
- REQUIRES_HUMAN_APPROVAL: the proposal is in scope but the autonomy ceiling or action rule requires a separately authenticated approval. No execution occurs.
- ALLOW: all deterministic contract checks pass, a current V2 assessment is ASSURED, and the contract permits autonomous execution. The API still only returns an evaluation; it does not execute the action.

Explicit denials take precedence over grants. Missing scope is not interpreted as permission. Malformed expiry data fails closed.

## Assessment semantics
V2 requires a named policy, at least one evidence record belonging to the assessed asset, and evidence support for every submitted metric. The underlying evaluator verifies evidence content hashes and evaluates policy rules. ASSURED is limited to the submitted policy, evidence, metrics and asset version; it is not a universal claim about agent safety.

## Current implementation limits
- SQLite single-instance persistence.
- No SSO/SCIM or authenticated approval workflow.
- No external immutable timestamping or independent evidence escrow.
- Python runtime guard SDK for wrapped local callable invocations, with post-execution receipts. It does not intercept unwrapped calls.
- No generic MCP proxy, provider-specific adapters, agent sandbox or automatic kill switch.
- No native connectors to model providers, MCP servers or enterprise identity systems.
- No independent penetration test or security certification.
- No production availability or SLA commitment.

Do not use the current release as the sole authorization control for high-impact production actions. Integrate an external policy enforcement point and independently authenticated identity/approval controls before relying on decisions operationally.


## Python runtime guard
The SDK is located at `sdk/python/aurelis_authority`. It calls the evaluation endpoint before invoking a local Python callable. A non-ALLOW result raises `AuthorityDenied` without invoking the callable. Successful or failed calls are followed by a receipt request. Successful receipts store a SHA-256 hash of the serialized return value, not the raw value.

This is an integration primitive, not a universal sandbox. It protects only code paths routed through the wrapper. A tool call made directly, from another process, or through another runtime is outside its control. If a tool runs but receipt submission fails, the SDK raises `ExecutionReceiptError`; operators must reconcile the underlying system before retrying.
