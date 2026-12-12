# Aurelis deployment and operations

## Public website

- Cloudflare Pages project: `aurelis`
- Public address: https://aurelis-7ij.pages.dev
- Source: `DT-09/Aurelis`, branch `main`
- Build output: `public/`
- Functions: repository-root `functions/`
- Deployment: Git-connected; pushes affecting `public/**` or `functions/**` trigger production builds.

The first verified deployment completed successfully on 12 December 2026. Cloudflare reported successful repository clone, asset publication and deployment.

## Enquiry intake

The public form posts to `POST /v1/authority/inquiries`. The Pages Function validates fields, rejects malformed requests, accepts a honeypot field, applies a basic per-IP-hash submission limit and writes to the D1 database.

- D1 database: `aurelis-inquiries`
- Pages binding: `AURELIS_DB`
- Maximum five submissions per IP hash in one hour.
- Raw client IP is not stored; a SHA-256 digest is used for the rate-limit key.
- Enquiry records older than 90 days are deleted during subsequent successful submissions.
- Do not invite prospects to submit credentials, customer records or confidential operational data.

## Private operator inbox

Open `https://aurelis-7ij.pages.dev/operator/`. The operator page is excluded from search indexing and requires the `AURELIS_OPERATOR_KEY` secret in the `X-Operator-Key` header. The secret is configured in Cloudflare Pages environment variables and is not committed to Git.

Rotate the key in Cloudflare Pages project settings if it is exposed. Update the production secret (and preview secret if previews are later enabled), then redeploy. Do not place it in website source, README files, public issues or customer messages.

## FastAPI authority backend

The Cloudflare Pages project hosts the marketing site and enquiry intake only. It does not host the FastAPI Authority API, SQLite store or runtime permit service.

The FastAPI service remains deployable with the repository's Dockerfile and Compose configuration. Before a customer pilot uses a remote backend, provision a separate trusted host, persistent database, TLS, backups, monitoring, access controls and rate limiting. Do not point a customer agent at the Pages static-site domain and assume the Authority API is available there.

For an initial pilot, the backend can be run in a customer-approved controlled environment using the documented container workflow. Keep test data synthetic unless a written scope and data-handling agreement authorise otherwise.

## Release checklist

- [x] Public site deployed to Cloudflare Pages.
- [x] D1 database created and bound to Pages Functions.
- [x] Public enquiry intake function deployed.
- [x] Private operator inbox function and page deployed.
- [x] Operator key configured as a Cloudflare secret.
- [x] Search indexing blocked for the operator route.
- [ ] End-to-end live form submission and inbox retrieval manually verified.
- [ ] FastAPI backend deployed separately.
- [ ] Customer pilot run against a real, authorised test agent.
- [ ] Security and data-retention review completed before handling customer-sensitive data.

The deployed site is a real public website. It is not evidence that the Authority API is already a hosted multi-tenant SaaS product.
