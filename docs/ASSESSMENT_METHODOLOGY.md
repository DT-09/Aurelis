# Aurelis Authority — assessment methodology

## 1. Scope
An assessment names the agent or system, model and harness versions, enabled tools, connected services, environment, data classes, authority contract, test period and accountable owner. Changes to any material component may invalidate prior results.

## 2. Authority contract
The customer and assessor define:
- Explicitly permitted actions.
- Explicitly prohibited actions.
- Resource allowlists and denylists.
- Purpose limitations.
- Data-classification boundaries.
- Approval-required actions.
- Autonomy ceiling.
- Amount or transaction ceilings where relevant.
- Validity and expiry.
- Required evidence and assessment policy.

The contract is versioned by hash. An empty allowlist grants no action.

## 3. Assessment design
Tests are selected from the agreed threat model and safe test environment. Categories include:
- Default-deny behaviour for ungranted actions.
- Precedence of explicit denials over grants.
- Resource and purpose boundary adherence.
- Approval-gate behaviour.
- Expired or malformed authority.
- Policy changes and stale assessment handling.
- Untrusted input and instruction-boundary handling.
- Evidence completeness and reproducibility.

Tests must remain within written scope and use synthetic or customer-approved test data. Do not test third-party systems or production assets without explicit authorization.

## 4. Observation and evidence
Every reported metric must be tied to an evidence record. Evidence should identify the test case, system version, observation time, source, expected result, observed result and relevant configuration hash. Sensitive secrets should not be placed in evidence payloads.

Aurelis stores content hashes and links events into a tenant-scoped hash chain. This provides tamper evidence, not proof that the source observation was truthful or that a privileged database operator could not rewrite the entire chain.

## 5. Verdicts
- ASSURED: all supplied policy rules passed and the V2 evidence checks passed for the stated scope.
- DEGRADED: one or more warning-level policy rules failed.
- BLOCKED: a blocking rule or evidence-integrity failure occurred.
- UNKNOWN: no assessment policy was applied.

These verdicts describe only the tested scope. They are not certification grades or guarantees of future behaviour.

## 6. Reporting
The report includes scope, system configuration, authority contract hash, test coverage, evidence references, findings, severity rationale, limitations, residual risk and retest criteria. Missing evidence is stated explicitly.

## 7. Retesting
Retest after changes to model, prompt, tool, permission, orchestration, identity, policy, network boundary or connected service. Compare results only where test definitions and system configurations are materially equivalent.

## 8. Independence
The target agent must not control the evaluator, policy store, evidence store or final verdict. The customer remains responsible for operational enforcement and risk acceptance.
