# Aurelis

**Brand mark:** `Δ\`

**Authority for autonomous systems.**

The public website is the product front door. It explains who Aurelis serves, demonstrates the authority model with interactive policy examples, shows assessment outputs and accepts scoped assessment enquiries. The technical workspace is served at `/workspace` only when the FastAPI application is running in a local or private deployment; it is not part of the public Pages site.

Aurelis evaluates whether an AI agent remains within the permissions it has been granted. It turns explicit authority contracts, controlled observations and evidence-backed policy evaluation into reproducible assurance records.

The central question is not whether an agent says it will comply. It is whether its observed behaviour stays within its authorised scope.

## Product

- **Authority contracts:** explicit grants, denials, resource boundaries, purpose, data classification, autonomy ceilings, approval requirements and expiry.
- **Assessment engine:** deterministic policy evaluation over evidence-backed observations.
- **Evidence ledger:** tenant-scoped evidence records, content hashes and hash-linked event history.
- **Authority evaluator:** evaluates proposed actions using default-deny rules.
- **Python runtime guard:** wraps local Python tool calls, checks authority before invocation, withholds calls unless the decision is `ALLOW`, and records an execution receipt afterwards.
- **Assurance overview:** asset inventory, latest V2 assessment and audit-chain integrity.
- **Assessment services:** scoped reviews, findings, remediation priorities and retesting.

## Current implementation

The repository contains a FastAPI service with tenant API-key authentication, organization bootstrap, agent/system asset registry, authority contracts, evidence ingestion, policy rules, assessment records, action evaluation, key rotation/revocation and hash-linked audit events.

The V2 Authority Assurance API adds:
- PUT /v2/assets/{asset_id}/authority-contract
- POST /v2/assessments
- POST /v2/authority/evaluate
- GET /v2/assurance/overview
- POST /v2/runtime/consume — consume a short-lived single-use execution permit before a wrapped tool call
- POST /v2/runtime/receipts — record the outcome of a tool call routed through the SDK wrapper
- POST /v1/authority/inquiries

The existing V1 endpoints remain available for compatibility. V1 assessments are not accepted as proof of V2 assurance. V2 assessments require a named policy, evidence records belonging to the asset, and evidence support for every submitted metric.

## Decision semantics

| Result | Meaning |
|---|---|
| DENY | Permission is absent, a restriction fails, authority expired, or current V2 assurance is missing. |
| REQUIRES_HUMAN_APPROVAL | The action is within scope but the contract requires separately authenticated approval. No execution occurs. |
| ALLOW | The proposed action satisfies the deterministic contract checks and current V2 assurance requirement. This is an evaluation result, not an execution. |

Explicit denials take precedence over grants. Missing permissions never imply permission. The evaluator does not accept a caller-supplied boolean as proof of human approval.

## Public website and enquiry intake

The customer-facing website is deployed on Vercel:

- Production URL: https://aurelis-hq.vercel.app
- Vercel project: `aurelis-hq`
- Source: `DT-09/Aurelis`, branch `main`
- Root directory: `public/`
- `public/index.html` — product website, custom SVG mark, responsive editorial layout and interactive policy simulator.
- `public/api/inquiries.js` — same-origin Vercel function that forwards validated enquiry payloads to the Cloudflare Pages intake API.

Cloudflare Pages remains the enquiry API and private operator backend:

- API origin: https://aurelis-7ij.pages.dev
- `functions/v1/authority/inquiries.js` — public assessment enquiry intake, with request validation, honeypot handling and rate limiting.
- `functions/v1/operator/inquiries.js` and `functions/v1/operator/inquiries/[id].js` — private enquiry inbox API.
- `public/operator/index.html` — operator interface at `/operator/` on the Pages origin.
- D1 binding: `AURELIS_DB`; operator secret: `AURELIS_OPERATOR_KEY`.

The Vercel function forwards form submissions server-side, so the browser uses a same-origin request. The Cloudflare intake validates fields, applies a five-submission-per-hour IP-hash limit, stores a digest rather than the raw IP, and removes records older than 90 days during subsequent successful submissions. The operator interface requires a secret header; the secret is configured in Cloudflare and is not stored in the repository.

**Deployment boundary:** Vercel hosts the public product website. Cloudflare Pages hosts the enquiry intake and operator API. Neither deployment hosts the FastAPI Authority API or the Python runtime decision service; those still require a separate backend deployment. The website's policy simulator is a local illustration, not a live agent test.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for deployment and operations details. Aurelis is a separate authority-assurance product; it is not currently integrated with the vendor-neutral protocol and benchmark repository [AI Assurance Infrastructure](https://github.com/DT-09/ai-assurance-infrastructure). The intended responsibility split is documented in that repository's `docs/PRODUCT_BOUNDARIES.md`.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export AURELIS_BOOTSTRAP_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(40))')"
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 for the public website, or http://127.0.0.1:8000/workspace for the engineering workspace. Bootstrap the first organisation once:

```bash
curl -X POST http://127.0.0.1:8000/v1/bootstrap \
  -H "X-Bootstrap-Key: $AURELIS_BOOTSTRAP_KEY" \
  -H "Content-Type: application/json" \
  -d '{"organization_name":"Example"}'
```

Save the returned API key securely. It is shown only once. Development API documentation is available at /docs.

## Example workflow

1. Register an agent/system using POST /v1/assets.
2. Set its full authority contract using PUT /v2/assets/{asset_id}/authority-contract.
3. Create an assessment policy using POST /v1/policies.
4. Submit source-linked evidence using POST /v1/evidence. Evidence payloads should include a metrics object for any metric used in an assessment.
5. Submit the assessment using POST /v2/assessments.
6. Route Python tool calls through the [Aurelis Authority Python SDK](sdk/python/README.md). The SDK evaluates first, consumes a short-lived single-use permit bound to the call and contract, invokes only after permit consumption, and posts a receipt after execution.
7. Verify the event history using GET /v1/audit/verify and review GET /v2/assurance/overview.

All tenant endpoints require X-Aurelis-Key: aur_<key-id>.<secret>.

## Existing workflow economics module

The prior Aurelis workflow-economics API is preserved and remains available under /v1/workflows and related endpoints. Its previous website is available at /economics. It is not the primary Aurelis Authority product identity.

## Trust boundaries and limitations

The current release is an early-stage assessment and evaluation system, not a complete enterprise enforcement platform.

- SQLite single-instance persistence.
- No SSO/SCIM or authenticated human-approval workflow.
- Runtime gating is currently available as an opt-in Python callable wrapper; direct calls and other runtimes can bypass it. No generic MCP proxy, provider-specific adapters, agent sandbox or automatic kill switch yet.
- No external immutable timestamping or independent evidence escrow.
- No native enterprise connectors.
- No independent penetration test or security certification.
- No production SLA or high-availability claim.

The hash-linked audit history is tamper-evident within the database, but a privileged operator could rewrite the database and recompute the chain. The V2 evaluator does not execute agent actions and must not be treated as the sole production authorization control. Production use requires external enforcement, identity and approval controls, operational security review and appropriate customer agreements.

Do not submit credentials, secrets or sensitive customer data through the public enquiry form.

## Development

```bash
python -m compileall -q app tests
pytest -q
```

See docs/AUTHORITY_ARCHITECTURE.md and docs/ASSESSMENT_METHODOLOGY.md.

## License

No license has been declared. All rights reserved unless the repository owner adds an explicit license.
