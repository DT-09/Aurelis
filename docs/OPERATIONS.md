# Aurelis Authority operations

## Product boundary
Aurelis provides tenant-scoped authority contracts, deterministic evaluation, evidence-backed assessments and a Python SDK wrapper for local tool calls. The SDK evaluates a proposed action before invoking the callable and records an execution receipt afterwards.

The SDK protects only calls routed through the wrapper. It is not a universal sandbox or a generic MCP proxy. Direct calls and other runtimes can bypass it.

## Local development
Requires Python 3.11+.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export AURELIS_BOOTSTRAP_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(40))')"
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. API documentation is available at /docs in development.

## Bootstrap an organisation
```bash
curl -X POST http://127.0.0.1:8000/v1/bootstrap \
  -H "X-Bootstrap-Key: $AURELIS_BOOTSTRAP_KEY" \
  -H "Content-Type: application/json" \
  -d '{"organization_name":"Example"}'
```

Store the returned API key in a secret manager. It is shown only once. The private operator inbox is available at `/operator`; enter the bootstrap key to review and update public assessment enquiries. Keep the bootstrap key out of customer-facing pages and shared devices.

## Assessment workflow
1. Register an agent using POST /v1/assets.
2. Set its V2 authority contract using PUT /v2/assets/{asset_id}/authority-contract.
3. Create an assessment policy using POST /v1/policies.
4. Submit source-linked evidence using POST /v1/evidence.
5. Submit an evidence-backed assessment using POST /v2/assessments.
6. Route Python tool calls through the SDK documented in sdk/python/README.md.
7. Review decisions and execution receipts through the audit endpoints.

## Container deployment
Set a random AURELIS_BOOTSTRAP_KEY of at least 32 characters and an explicit AURELIS_CORS_ORIGINS list. Then run:
```bash
docker compose up --build -d
```

The Compose configuration uses a persistent named volume, non-root execution, a read-only root filesystem and dropped Linux capabilities. This is a single-instance evaluation deployment, not a high-availability production architecture.

## Operational limitations and production gates
- SQLite is single-instance storage; do not scale to multiple application replicas.
- Configure TLS at a trusted reverse proxy and restrict network access.
- Add rate limiting and abuse controls for public inquiry intake.
- Establish backups and test restore procedures.
- Establish monitoring and an owner for public inquiries.
- Define retention and deletion procedures.
- Add SSO or suitable access controls before enterprise deployment.
- Conduct security review and incident-response exercises.
- Use PostgreSQL and migrations before multi-instance deployment.
- Add external immutable evidence anchoring before making stronger tamper-resistance claims.
- Verify every execution path is routed through a trusted enforcement point before claiming runtime protection.
- Do not claim production availability, independent audit status or security certification without evidence.
