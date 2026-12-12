const allowedOrigins = new Set([
  "https://aurelis-dt09.vercel.app",
  "https://aurelis-7ij.pages.dev"
]);

function corsHeaders(request) {
  const origin = request.headers.get("Origin") || "";
  const headers = {
    "Vary": "Origin",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400"
  };
  if (allowedOrigins.has(origin)) headers["Access-Control-Allow-Origin"] = origin;
  return headers;
}

const json = (request, body, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: {
    ...corsHeaders(request),
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff"
  }
});

const clean = (value, max) => typeof value === "string"
  ? value.trim().replace(/\\s+/g, " ").slice(0, max)
  : "";

async function digest(value) {
  const bytes = new TextEncoder().encode(value);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
}

export async function onRequestOptions({ request }) {
  return new Response(null, { status: 204, headers: corsHeaders(request) });
}

export async function onRequestPost({ request, env }) {
  const length = Number(request.headers.get("content-length") || 0);
  if (length > 12000) return json(request, { detail: "Request too large." }, 413);

  let body;
  try { body = await request.json(); }
  catch { return json(request, { detail: "A valid JSON body is required." }, 400); }

  // Quietly accept the honeypot without storing the submission.
  if (clean(body.website, 200)) return json(request, { inquiry_id: "received" }, 201);

  const item = {
    name: clean(body.name, 120),
    company: clean(body.company, 160),
    email: clean(body.email, 254).toLowerCase(),
    role: clean(body.role, 120),
    workflow: clean(body.workflow, 200),
    challenge: typeof body.challenge === "string" ? body.challenge.trim().slice(0, 3000) : ""
  };
  if (item.name.length < 2 || item.company.length < 2 || item.role.length < 2 ||
      item.workflow.length < 3 || item.challenge.length < 20 ||
      !/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(item.email)) {
    return json(request, { detail: "Please complete all required fields with valid information." }, 422);
  }

  const ip = request.headers.get("CF-Connecting-IP") || "unknown";
  const ipHash = await digest("aurelis-intake-v1:" + ip);
  const rate = await env.AURELIS_DB.prepare(
    "SELECT COUNT(*) AS total FROM inquiries WHERE ip_hash = ? AND julianday(created_at) >= julianday('now', '-1 hour')"
  ).bind(ipHash).first();
  if ((rate?.total || 0) >= 5) return json(request, { detail: "Please wait before submitting another enquiry." }, 429);

  const id = crypto.randomUUID();
  const created = new Date().toISOString();
  await env.AURELIS_DB.prepare(
    "INSERT INTO inquiries (id,name,company,email,role,workflow,challenge,status,ip_hash,created_at) VALUES (?,?,?,?,?,?,?,'new',?,?)"
  ).bind(id, item.name, item.company, item.email, item.role, item.workflow, item.challenge, ipHash, created).run();

  await env.AURELIS_DB.prepare(
    "DELETE FROM inquiries WHERE julianday(created_at) < julianday('now', '-90 days')"
  ).run();

  return json(request, { inquiry_id: id }, 201);
}
