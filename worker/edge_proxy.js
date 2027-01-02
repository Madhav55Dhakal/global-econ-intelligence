export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    const allowOrigin = origin === env.ALLOWED_ORIGIN ? origin : env.ALLOWED_ORIGIN;
    const cors = {
      "Access-Control-Allow-Origin": allowOrigin,
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    if (url.pathname === "/v1/snapshot") {
      return this.handleSnapshot(request, env, ctx, cors);
    }
    if (url.pathname === "/v1/ask" && request.method === "POST") {
      return this.handleAsk(request, env, cors);
    }

    return new Response(JSON.stringify({ error: "Not found" }), {
      status: 404,
      headers: { ...cors, "Content-Type": "application/json" },
    });
  },

  async handleSnapshot(request, env, ctx, cors) {
    const url = new URL(request.url);
    const ttl = Math.max(30, Number(env.CACHE_TTL_SECONDS || 300));
    const cacheKey = new Request(url.toString(), { method: "GET" });
    const cached = await caches.default.match(cacheKey);
    if (cached) {
      const headers = new Headers(cached.headers);
      const asof = headers.get("X-GEI-AsOf") || new Date().toISOString();
      const ageSeconds = Math.max(0, Math.floor((Date.now() - Date.parse(asof)) / 1000));
      headers.set("X-GEI-Age-Seconds", String(ageSeconds));
      headers.set("X-GEI-Cache", "HIT");
      Object.entries(cors).forEach(([k, v]) => headers.set(k, v));
      return new Response(cached.body, { status: cached.status, headers });
    }

    const upstreamUrl = env.UPSTREAM_SNAPSHOT_URL || "";
    const payload = {
      status: upstreamUrl ? "ok" : "unconfigured",
      source_tier: "cached_snapshot_only",
      asof: new Date().toISOString(),
    };
    if (upstreamUrl) {
      const res = await fetch(upstreamUrl, { cf: { cacheTtl: ttl, cacheEverything: true } });
      payload.data = res.ok ? await res.json() : { http_status: res.status };
      if (!res.ok) payload.status = "upstream_error";
    }

    const resp = new Response(JSON.stringify(payload), {
      status: 200,
      headers: {
        ...cors,
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": `public, max-age=${ttl}, s-maxage=${ttl}`,
        "X-GEI-AsOf": payload.asof,
        "X-GEI-Age-Seconds": "0",
        "X-GEI-Cache": "MISS",
      },
    });
    ctx.waitUntil(caches.default.put(cacheKey, resp.clone()));
    return resp;
  },

  async handleAsk(request, env, cors) {
    const apiKey = env.GEMINI_API_KEY || "";
    if (!apiKey) {
      return new Response(JSON.stringify({ ok: false, reason: "missing_worker_key" }), {
        status: 503,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    }

    let body = {};
    try { body = await request.json(); } catch (_) {}
    const question = String(body.question || "").slice(0, 2000);
    const mode = String(body.mode || "auto").slice(0, 40);
    const evidence = JSON.stringify(body.evidence || []).slice(0, 12000);
    const model = env.GEMINI_MODEL || "gemini-2.5-flash";

    const prompt = [
      "You are the Hybrid AI Economist.",
      "Answer strictly from the supplied evidence rows. Never invent numbers, years, or missing values.",
      "Cite inline evidence keys like [ISO3:YEAR:INDICATOR] when referencing figures.",
      "Separate descriptive facts, caveats, and conditional scenarios clearly.",
      `Mode: ${mode}`,
      `Question: ${question}`,
      `Evidence: ${evidence}`,
    ].join("\n\n");

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);

    try {
      const res = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`,
        {
          method: "POST",
          signal: controller.signal,
          headers: {
            "Content-Type": "application/json",
            "x-goog-api-key": apiKey,
          },
          body: JSON.stringify({
            contents: [{ role: "user", parts: [{ text: prompt }] }],
            generationConfig: { temperature: 0.2, maxOutputTokens: 900 },
          }),
        }
      );
      if (!res.ok) {
        return new Response(JSON.stringify({ ok: false, reason: "upstream_error", status: res.status }), {
          status: 502,
          headers: { ...cors, "Content-Type": "application/json" },
        });
      }
      const data = await res.json();
      const text = (data?.candidates?.[0]?.content?.parts || [])
        .map((p) => p?.text || "")
        .join("")
        .trim();

      return new Response(JSON.stringify({
        ok: Boolean(text),
        engine: "gemini-worker-grounded",
        model,
        answer: text,
      }), {
        status: 200,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    } catch (err) {
      return new Response(JSON.stringify({ ok: false, reason: "timeout_or_network" }), {
        status: 504,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    } finally {
      clearTimeout(timeout);
    }
  },
};
