# Aurelis — product vision

## Category
AI agent authority assurance and runtime control.

## Mission
Give organisations a reliable way to define, test, enforce and evidence the authority granted to autonomous AI systems.

An AI agent may have technical access to a tool without having permission to use it for every purpose, resource or consequence. Aurelis makes that distinction explicit and enforceable for covered execution paths.

## The expensive problem
Organisations are connecting AI agents to systems that hold business data and perform consequential operations. Prompts and model instructions are not access-control boundaries. Existing identity, API gateway and observability products may cover parts of the problem, but teams still need to understand whether a particular agent's actions conform to a specific business authority contract.

Aurelis must integrate with existing identity and security infrastructure, not claim to replace it.

## Initial customer
AI agent development companies and software vendors deploying Python-based agents into business workflows.

The initial buyer is a founder, CTO or engineering lead with:
- a working agent and tool inventory;
- a consequential action or data boundary;
- a customer or release requirement to demonstrate permission controls;
- a safe test harness using synthetic or approved data;
- authority to approve a bounded paid pilot.

## Core product
1. **Agent registry** — agent identity, owner, runtime, version, purpose and connected tools.
2. **Authority contracts** — explicit grants, denials, resources, purpose, data classes, approval requirements, autonomy ceilings and expiry.
3. **Deterministic evaluator** — default-deny policy decisions independent of the agent's language-model reasoning.
4. **Runtime guard** — a Python SDK wrapper that requests a decision, consumes a short-lived single-use permit bound to the call and contract version, then invokes the wrapped callable.
5. **Execution receipts** — evidence of successful or failed calls routed through the wrapper.
6. **Assurance engine** — evidence-backed assessment records, test scenarios, findings and retest history.
7. **Operator workspace** — agent inventory, assessment workspace and private enquiry inbox.

## Initial commercial wedge
Start with one agent and one workflow. The first offer is a fixed-scope paid Authority Assessment Pilot for Python-based agents. It defines an authority contract, runs agreed scenarios in a controlled test harness, verifies that denied wrapped calls are not invoked, records receipts and reports bypass paths and limitations.

The proposed founding pilot price is USD 250 for a limited scope. This is a pricing experiment, not validated willingness to pay.

## Product invariants
- Default deny: missing permission never implies permission.
- Explicit denials take precedence over grants.
- Policy decisions are deterministic and separate from model reasoning.
- A non-ALLOW decision must not invoke a callable routed through the SDK.
- Execution permits are short-lived, single-use and bound to the evaluated call and contract version.
- A receipt is not proof of truth beyond the covered integration and evidence source.
- Unwrapped calls and unsupported runtimes remain outside the SDK's protection.
- Every assurance claim is scoped to a tested configuration and evidence set.
- No universal safety, certification or compliance claims.

## What Aurelis is not
- Not a generic chatbot or prompt-injection scanner.
- Not a replacement for enterprise identity providers or API gateways.
- Not a universal sandbox or complete agent firewall.
- Not an independent certification body or statutory auditor.
- Not an assurance guarantee for unobserved or unwrapped execution paths.

## Current implementation boundary
Implemented: FastAPI service, tenant API-key authentication, agent/system registry, V2 authority contracts, deterministic evaluation, evidence-backed assessments, hash-linked event history, short-lived single-use runtime permits, a Python SDK wrapper, execution receipts, a private operator enquiry inbox, Docker packaging and CI tests.

Not implemented: generic MCP proxy, provider-specific agent adapters, authenticated human approvals, SSO/SCIM, fine-grained RBAC, PostgreSQL/high availability, external immutable evidence anchoring, rate limiting, independent penetration testing, security certification or a verified production deployment.

The current release is an early-stage technical pilot platform. Use synthetic data by default. Do not claim that an entire agent is protected unless all relevant execution paths are routed through and tested against a trusted enforcement point.

## North-star outcome
For each in-scope agent, the customer can answer:
1. Who owns it and what authority does it have?
2. Which actions and resources are explicitly permitted or prohibited?
3. Are covered tool calls gated before execution?
4. Can the customer inspect the decision and execution evidence?
5. Which paths remain unprotected?
6. What changed since the last assessment?
