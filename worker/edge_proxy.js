export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    const allowOrigin = origin === env.ALLOWED_ORIGIN ? origin : env.ALLOWED_ORIGIN;
    const cors = {
      "Access-Control-Allow-Origin": allowOrigin,
      "Access-Control-Allow-Methods": "GET, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }
    if (url.pathname !== "/v1/snapshot") {
      return new Response(JSON.stringify({ error: "Not found" }), {
        status: 404,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    }

    const ttl = Math.max(30, Number(env.CACHE_TTL_SECONDS || 300));
    const cacheKey = new Request(url.toString(), { method: "GET" });
    const cache = caches.default;
    const cached = await cache.match(cacheKey);
    if (cached) {
      const headers = new Headers(cached.headers);
      const asof = headers.get("X-GEI-AsOf") || new Date().toISOString();
      const ageSeconds = Math.max(0, Math.floor((Date.now() - Date.parse(asof)) / 1000));
      headers.set("X-GEI-Age-Seconds", String(ageSeconds));
      headers.set("X-GEI-Cache", "HIT");
      Object.entries(cors).forEach(([k, v]) => headers.set(k, v));
      return new Response(cached.body, { status: cached.status, headers });
    }

    // Plug in a licensed feed / approved FRED endpoint via Worker secrets (never in browser code).
    const upstreamUrl = env.UPSTREAM_SNAPSHOT_URL || "";
    let payload = {
      status: "unconfigured",
      source_tier: "cached_snapshot_only",
      asof: new Date().toISOString(),
      note: "Configure UPSTREAM_SNAPSHOT_URL or licensed provider adapter in Worker secrets.",
    };

    if (upstreamUrl) {
      const res = await fetch(upstreamUrl, { cf: { cacheTtl: ttl, cacheEverything: true } });
      if (res.ok) {
        payload = {
          status: "ok",
          source_tier: "edge_cached_proxy",
          asof: new Date().toISOString(),
          data: await res.json(),
        };
      } else {
        payload.status = "upstream_error";
        payload.http_status = res.status;
      }
    }

    const body = JSON.stringify(payload);
    const resp = new Response(body, {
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
    ctx.waitUntil(cache.put(cacheKey, resp.clone()));
    return resp;
  },
};
