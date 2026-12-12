# Aurelis deployment and operations

## Public website

- Vercel project: `aurelis-hq`
- Production address: https://aurelis-hq-dt09.vercel.app
- Source: `DT-09/Aurelis`, branch `main`
- Root directory: `public/`
- Build mode: static deployment; no build command is required.
- Public entrypoint: `public/index.html`
- Same-origin enquiry proxy: `public/api/inquiries.js`

The public site uses an equilateral-triangle and equal-length diagonal SVG mark, an editorial product narrative, interactive authority console, four-case local policy simulator, audience and use-case sections, assessment workflow, deliverables, SDK integration guidance and an assessment enquiry form. The simulator is illustrative; it does not connect to an agent or execute a tool call.

## Enquiry intake and operator inbox

The browser submits enquiries to the same-origin Vercel route `POST /api/inquiries`. The Vercel function forwards the request server-side to the Cloudflare Pages API origin:

- API origin: https://aurelis-7ij.pages.dev
- Cloudflare Pages project: `aurelis`
- Source: `DT-09/Aurelis`, branch `main`
- Function: `POST /v1/authority/inquiries`
- D1 database: `aurelis-inquiries`
- Pages binding: `AURELIS_DB`

The Vercel route accepts POST requests from the production site and forwards JSON to the Pages Function. The Pages Function validates fields, rejects malformed requests, accepts a honeypot field, applies a five-submission-per-IP-hash limit and writes to D1.

- Raw client IP is not stored; a SHA-256 digest is used for the rate-limit key.
- Enquiry records older than 90 days are deleted during subsequent successful submissions.
- Do not invite prospects to submit credentials, customer records or confidential operational data.

The private operator interface is available at `https://aurelis-7ij.pages.dev/operator/`. It is excluded from search indexing and requires the `AURELIS_OPERATOR_KEY` secret in the `X-Operator-Key` header. The secret is configured in Cloudflare Pages environment variables and is not committed to Git.

Rotate the key in Cloudflare Pages project settings if it is exposed. Update the production secret (and preview secret if previews are enabled), then redeploy. Do not place it in website source, README files, public issues or customer messages.

## FastAPI authority backend

Neither Vercel nor Cloudflare Pages hosts the FastAPI Authority API, SQLite store or runtime permit service.

The FastAPI service remains deployable with the repository's Dockerfile and Compose configuration. Before a customer pilot uses a remote backend, provision a separate trusted host, persistent database, TLS, backups, monitoring, access controls and rate limiting. Do not point a customer agent at either static website origin and assume the Authority API is available there.

For an initial pilot, the backend can be run in a customer-approved controlled environment using the documented container workflow. Keep test data synthetic unless a written scope and data-handling agreement authorise otherwise.

## Release checklist

- [x] Public product website deployed to Vercel.
- [x] Cloudflare Pages enquiry intake function deployed.
- [x] Same-origin Vercel enquiry proxy deployed with the public site.
- [x] D1 database created and bound to Pages Functions.
- [x] Private operator inbox function and page deployed.
- [x] Operator key configured as a Cloudflare secret.
- [x] Search indexing blocked for the operator route.
- [ ] End-to-end live form submission and inbox retrieval manually verified.
- [ ] FastAPI backend deployed separately.
- [ ] Customer pilot run against a real, authorised test agent.
- [ ] Security and data-retention review completed before handling customer-sensitive data.

The public website and enquiry infrastructure are deployed. This does not establish that the Authority API is already a hosted multi-tenant SaaS product.
