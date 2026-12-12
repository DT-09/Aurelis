module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");

  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ detail: "Method not allowed." });
  }

  const origin = req.headers.origin;
  const allowedOrigins = new Set(["https://aurelis-hq.vercel.app", "https://aurelis-hq-dt09.vercel.app", "https://aurelis-dt09.vercel.app"]);
  if (origin && !allowedOrigins.has(origin)) {
    return res.status(403).json({ detail: "Origin not allowed." });
  }

  let payload = req.body;
  if (typeof payload === "string") {
    try { payload = JSON.parse(payload); }
    catch { return res.status(400).json({ detail: "A valid JSON body is required." }); }
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return res.status(400).json({ detail: "A valid JSON body is required." });
  }

  try {
    const upstream = await fetch("https://aurelis-7ij.pages.dev/v1/authority/inquiries", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const result = await upstream.json().catch(() => ({ detail: "The enquiry service returned an invalid response." }));
    return res.status(upstream.status).json(result);
  } catch {
    return res.status(502).json({ detail: "The enquiry service is temporarily unavailable." });
  }
};
