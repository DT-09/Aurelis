# Aurelis architecture

## Product
Aurelis is an AI agent authority assurance and runtime-control platform. It defines explicit authority contracts, evaluates proposed actions deterministically, gates covered Python tool calls with short-lived permits and records execution receipts.

The existing workflow-economics module is preserved as a separate legacy surface at `/economics`.

## Request and execution path
1. **Agent registry** — identifies the agent, owner, version and purpose.
2. **Authority contract** — defines grants, denials, resource boundaries, purpose, data classifications, approval requirements, autonomy ceiling and expiry.
3. **V2 evaluator** — evaluates proposed actions with default-deny semantics and checks that required assurance is current for the exact contract hash.
4. **Permit issuance** — for SDK calls, issues a short-lived single-use permit bound to the decision, contract hash and call-argument hash.
5. **Permit consumption** — validates the permit and rechecks the current contract and assurance before the SDK invokes the local callable.
6. **Execution receipt** — records success or failure and appends an event to the tenant-scoped hash-linked audit history.
7. **Assurance overview** — presents registered assets, current assessments and audit-chain integrity.

## Trust boundaries
- The agent and all submitted observations are untrusted.
- The evaluator is separate from the agent's reasoning process.
- The Python SDK only protects calls routed through its wrapper. Unwrapped calls and other runtimes can bypass it.
- A tool may have executed even if receipt submission later fails. Operators must reconcile state before retrying.
- The audit chain is stored in the same SQLite database and is not an externally immutable evidence anchor.

## Current implementation limits
- SQLite single-instance persistence.
- No generic MCP proxy or provider-specific agent adapters.
- No authenticated human-approval workflow, SSO/SCIM or fine-grained RBAC.
- No sandbox, universal interception or automatic kill switch.
- No external immutable timestamping or independent evidence escrow.
- No rate limiting or independent security review.
- No verified production deployment or availability SLA.

Do not use the current release as the sole control for high-impact production operations. A customer must test every relevant execution path and deploy the service with appropriate TLS, access controls, backups, monitoring and operational procedures.
