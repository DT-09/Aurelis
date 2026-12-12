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

export async function onRequestPut({ request, env, params }) {
  if (!authorised(request, env)) return json({ detail: "Not found." }, 404);
  let body;
  try { body = await request.json(); }
  catch { return json({ detail: "A valid JSON body is required." }, 400); }
  const allowed = ["new", "contacted", "qualified", "closed"];
  if (!allowed.includes(body.status)) return json({ detail: "Invalid status." }, 422);
  const result = await env.AURELIS_DB.prepare(
    "UPDATE inquiries SET status = ? WHERE id = ?"
  ).bind(body.status, params.id).run();
  if (!result.meta?.changes) return json({ detail: "Enquiry not found." }, 404);
  return json({ inquiry_id: params.id, status: body.status });
}
