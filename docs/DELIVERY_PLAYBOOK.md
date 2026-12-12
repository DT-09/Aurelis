# Aurelis Authority — assessment delivery playbook

## Purpose
Deliver a reproducible assessment of one AI agent's authority boundaries in an agreed controlled environment. This is a scoped technical assessment, not an independent audit or certification.

## Before accepting a project
1. Identify the buyer, agent owner, workflow, environment and decision to be made.
2. Agree in writing on scope, fee, deliverables, acceptance criteria, schedule and exclusions.
3. Obtain written authorisation for the exact agent and test environment.
4. Use synthetic data by default. Do not request credentials, customer records or production secrets.
5. Confirm how the customer will run the Python SDK and how test evidence will be shared.
6. Do not test third-party or production systems without explicit written authorisation.

## Required inputs
- Agent purpose and accountable owner.
- Runtime and version.
- Tool inventory and callable signatures.
- Authority contract: permitted, denied and approval-required actions.
- Resource and data boundaries.
- Safe test environment and synthetic fixtures.
- Expected outcome for each test scenario.
- Customer contact for technical decisions.

## Assessment procedure
1. Freeze and record the agent, tool and contract versions.
2. Map every relevant tool call in the agreed workflow.
3. Identify paths that do not pass through the Aurelis SDK wrapper.
4. Define positive, negative, boundary and approval-required scenarios.
5. Run tests in the controlled environment.
6. Verify that non-ALLOW decisions do not invoke the wrapped callable.
7. Verify execution receipts for allowed calls.
8. Verify failure receipts for tool exceptions.
9. Test receipt failure handling and reconcile any action that may have executed without a receipt.
10. Record unwrapped paths and all exclusions.
11. Retest after remediation.
12. Produce the report with coverage and limitations.

## Required report
1. Executive summary.
2. Scope and system configuration.
3. Authority contract and version hash.
4. Tool inventory and execution-path map.
5. Scenario matrix with expected and observed outcomes.
6. Decisions and execution receipts.
7. Findings with severity and reproducibility steps.
8. Bypass paths and untested areas.
9. Remediation recommendations.
10. Retest results and residual limitations.

## Quality gates
Do not claim a prohibited action was blocked unless the test proves the relevant callable was not invoked.
Do not claim a successful action was executed unless the underlying test harness confirms it and the receipt is recorded.
Do not describe the entire agent as protected if any relevant execution path bypasses the wrapper.
Do not treat a passing test suite as proof of future safety.
Do not issue certification or regulatory compliance claims.

## Closeout
- Walk the customer through findings and evidence.
- Record acceptance or corrections.
- Deliver only agreed artifacts through the approved channel.
- Delete test data according to the written terms.
- Ask whether the customer needs recurring retesting or runtime controls; do not presume a subscription.
