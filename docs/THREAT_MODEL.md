# Aurelis Authority — threat model

## Protected assets
Tenant records, API credentials, authority contracts, evidence, policy definitions, decisions, execution receipts, inquiry records and audit history.

## Implemented controls
- One-time organisation bootstrap guarded by a deployment secret.
- Salted PBKDF2-HMAC-SHA256 API-key verification.
- Tenant-scoped queries and foreign-key constraints for core tenant data.
- Strict request schemas; unknown fields are rejected.
- Default-deny authority evaluation; explicit denials take precedence.
- Evidence content hashes and a per-tenant hash-linked event chain.
- Runtime receipt endpoint accepts only recorded ALLOW decisions and enforces one receipt per decision.
- Python SDK evaluates before invoking wrapped local callables and withholds calls on non-ALLOW or API failure.
- Private operator inquiry endpoints require the bootstrap key.
- Production startup rejects weak bootstrap secrets and wildcard CORS.
- Non-root container, read-only root filesystem and dropped Linux capabilities.

## Trust boundaries
- The agent and all submitted observations are untrusted.
- The V2 evaluator decides only from the stored authority contract, current assessment and submitted proposal.
- The Python SDK only governs calls routed through its wrapper. Unwrapped calls, alternate processes and other runtimes can bypass it.
- A successful tool call may occur before receipt submission fails. Operators must reconcile state before retrying.
- The operator inbox uses the bootstrap secret and should be accessed only over TLS by an authorised operator.
- The hash chain is stored in the same database and is not an externally immutable audit anchor.

## Known limitations
- No SSO, SCIM, fine-grained RBAC or authenticated human-approval workflow.
- No generic MCP proxy or provider-specific agent adapters.
- No sandbox or automatic kill switch.
- SQLite is single-instance storage; no HA claim.
- No external immutable timestamping or independent evidence escrow.
- No rate limiting or abuse controls built into the public inquiry route.
- No independent penetration test or compliance certification.

Do not expose the API directly to untrusted networks without TLS termination, network controls, backups, monitoring and rate limiting. Never commit secrets or customer evidence. Do not claim an entire agent is protected unless every relevant execution path has been routed through and tested against a trusted enforcement point.
