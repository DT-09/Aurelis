# Aurelis Authority — commercial product

## Category
AI agent authority assurance and runtime control.

## Product promise
Aurelis helps AI agent developers define what an agent is permitted to do, test whether its actions conform to that authority, gate covered Python tool calls before execution, and retain evidence of the decision and execution outcome.

Aurelis is not a general-purpose cybersecurity suite, a certification body, or a guarantee that an agent is safe.

## Initial customer
AI agent development companies and software vendors deploying Python-based agents into customer business workflows.

### Buyer map
- Economic buyer: founder, CTO or head of engineering.
- Technical champion: AI platform lead or agent engineer.
- Risk stakeholder: security or platform engineering lead.
- Initial qualification: the company has a working agent, at least one tool with meaningful business impact, and a concrete need to demonstrate or enforce permission boundaries.

## First product: Authority Assessment Pilot
A fixed-scope paid engagement to test one agent against a documented authority contract in a controlled, non-production environment.

Proposed founding pilot:
- One agent and one workflow.
- One Python execution path using the Aurelis SDK wrapper.
- Up to 20 agreed test scenarios.
- Synthetic or customer-approved test data only.
- One authority contract and one policy.
- A findings report with decision traces, execution receipts, bypass limitations and remediation priorities.
- Target delivery: five business days after a working test harness and agreed scope are available.

Proposed test price: USD 250 fixed fee for the first limited founding pilots. This is a pricing experiment, not validated willingness to pay. Confirm scope, payment responsibility, data handling and delivery acceptance in writing before starting.

## Deliverables
1. Agent and tool inventory for the agreed scope.
2. Authority contract with explicit grants, denials, resource limits and approval requirements.
3. Test scenario matrix with expected outcomes.
4. Recorded ALLOW, DENY and REQUIRES_HUMAN_APPROVAL decisions.
5. Execution receipts for calls routed through the SDK.
6. Findings, coverage gaps and bypass analysis.
7. Remediation plan and retest results.

## What the customer is buying
- A repeatable test of one agent's authority boundaries.
- A practical integration pattern for gating covered Python tool calls.
- Evidence of decisions and observed execution outcomes.
- A clear list of remaining risks and unprotected paths.

## What is not included
- Universal protection of all agent runtimes.
- Provider-specific integrations or a generic MCP proxy.
- Protection of calls that bypass the SDK wrapper.
- Production deployment, high availability or security certification.
- Independent audit opinions or regulatory compliance attestations.
- Testing third-party or production systems without explicit written authorisation.
- Handling secrets, personal data or confidential customer records in an unapproved environment.

## Recurring product path
After pilot validation, offer a recurring per-agent runtime subscription only when the customer has:
- Routed all relevant tool calls through a trusted enforcement point.
- A durable deployment with backups, access controls and monitoring.
- A repeatable need for policy updates, test reruns and evidence retention.
- A named operational owner and budget.

Potential recurring capabilities: runtime decisions and receipts, policy versioning, scheduled conformance tests, regression comparisons, agent inventory and audit exports. These are roadmap capabilities until implemented and verified.

## Commercial validation gates
1. Interview 10 qualified agent developers or deployment companies.
2. Obtain at least three real agent workflows and permission models for review.
3. Secure one paid pilot with written scope and a named buyer.
4. Deliver the report and confirm whether the buyer would pay for repeat testing.
5. Convert to recurring only when there is a monthly operational job and a working production control path.

Interest, free trials and verbal praise are not revenue validation.
