const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" }
});

function authorised(request, env) {
  const supplied = request.headers.get("X-Operator-Key") || "";
  const expected = env.AURELIS_OPERATOR_KEY || "";
  if (!expected || supplied.length !== expected.length) return false;
  let difference = 0;
  for (let i = 0; i < expected.length; i++) difference |= supplied.charCodeAt(i) ^ expected.charCodeAt(i);
  return difference === 0;
}

export async function onRequestGet({ request, env }) {
  if (!authorised(request, env)) return json({ detail: "Not found." }, 404);
  const requested = Number(new URL(request.url).searchParams.get("limit") || 100);
  const limit = Number.isInteger(requested) ? Math.max(1, Math.min(200, requested)) : 100;
  const result = await env.AURELIS_DB.prepare(
    "SELECT id,name,company,email,role,workflow,challenge,status,created_at FROM inquiries ORDER BY created_at DESC LIMIT ?"
  ).bind(limit).all();
  return json({ items: result.results || [], count: (result.results || []).length });
}
