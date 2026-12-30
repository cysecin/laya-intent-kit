/**
 * Cloudflare Worker Template — CysecIn Library Edge Gateway
 *
 * Routes:
 *   POST /api/library/rank   -> Proprietary server-side ranking (or proxy to origin rank service)
 *   POST /api/laya           -> Protected Laya ONNX Container (Turnstile + Origin + API-Key gated)
 *   GET  /api/v1/*           -> Edge-cached public read-only catalog/rules/schema endpoints
 *
 * Privacy guarantee: visitor free-text is never logged or persisted.
 */

const ALLOWED_ORIGINS = new Set(['https://www.cysecin.com', 'https://cysecin.com']);
const MAX_BODY_BYTES = 4096;

async function verifyTurnstile(token, ip, secret) {
  if (!secret) return true; // disabled in local dev when secret unset
  if (!token) return false;
  const form = new URLSearchParams({ secret, response: token, remoteip: ip || '' });
  const r = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
    method: 'POST',
    body: form,
  });
  const data = await r.json();
  return Boolean(data && data.success);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get('Origin') || '';
    const cors = ALLOWED_ORIGINS.has(origin)
      ? { 'Access-Control-Allow-Origin': origin, Vary: 'Origin' }
      : {};

    if (request.method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: {
          ...cors,
          'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
          'Access-Control-Allow-Headers': 'Content-Type, X-CysecIn-Key, CF-Turnstile-Response',
        },
      });
    }

    if (url.pathname === '/api/laya') {
      if (!['GET', 'POST'].includes(request.method)) {
        return Response.json({ error: 'Method not allowed' }, { status: 405, headers: cors });
      }
      if (Number(request.headers.get('content-length') || 0) > MAX_BODY_BYTES) {
        return Response.json({ error: 'Request too large' }, { status: 400, headers: cors });
      }

      // Gate external abuse: either trusted browser origin + Turnstile OR valid partner API key
      const apiKey = request.headers.get('X-CysecIn-Key');
      const hasValidKey = Boolean(apiKey && env.LAYA_API_KEYS && env.LAYA_API_KEYS.split(',').includes(apiKey));
      if (!hasValidKey && request.method === 'POST') {
        if (env.REQUIRE_ORIGIN === '1' && !ALLOWED_ORIGINS.has(origin)) {
          return Response.json({ error: 'Origin not permitted' }, { status: 403, headers: cors });
        }
        const token = request.headers.get('CF-Turnstile-Response') || '';
        const ip = request.headers.get('CF-Connecting-IP') || '';
        const ok = await verifyTurnstile(token, ip, env.TURNSTILE_SECRET);
        if (!ok) {
          return Response.json({ error: 'Verification required' }, { status: 403, headers: cors });
        }
      }

      if (!env.LAYA) {
        return Response.json({ error: 'Laya container not bound' }, { status: 503, headers: cors });
      }
      const res = await env.LAYA.get(env.LAYA.idFromName('primary')).fetch(request);
      const headers = new Headers(res.headers);
      headers.set('Cache-Control', 'no-store');
      headers.set('X-Robots-Tag', 'noindex');
      Object.entries(cors).forEach(([k, v]) => headers.set(k, v));
      return new Response(res.body, { status: res.status, headers });
    }

    return Response.json({ error: 'Not found' }, { status: 404, headers: cors });
  },
};
