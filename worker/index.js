// Serves the private half of the thite.site index to people signed in through Cloudflare Access.
// Access gates this hostname at the edge; the JWT is checked again here, so if the Access app is
// missing or misconfigured every request gets a 401 rather than the list.

const BASE = '/api/thite-index';
const JWKS_TTL_MS = 5 * 60_000;
let jwks = { fetchedAt: 0, keys: new Map() };

const b64url = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
const decode = s => JSON.parse(new TextDecoder().decode(b64url(s)));

async function signingKey(team, kid) {
  if (Date.now() - jwks.fetchedAt > JWKS_TTL_MS || !jwks.keys.has(kid)) {
    const res = await fetch(`https://${team}/cdn-cgi/access/certs`);
    if (!res.ok) throw new Error(`JWKS fetch failed: ${res.status}`);
    const { keys } = await res.json();
    jwks = { fetchedAt: Date.now(), keys: new Map(keys.map(k => [k.kid, k])) };
  }
  const jwk = jwks.keys.get(kid);
  if (!jwk) throw new Error('unknown key');
  return crypto.subtle.importKey('jwk', { kty: jwk.kty, n: jwk.n, e: jwk.e, alg: 'RS256', ext: true },
    { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
}

async function verify(token, team, aud) {
  if (!token || !team || !aud) throw new Error('missing token or Access config');
  const [h, p, s] = token.split('.');
  const header = decode(h);
  if (header.alg !== 'RS256') throw new Error('unexpected alg');
  const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', await signingKey(team, header.kid),
    b64url(s), new TextEncoder().encode(`${h}.${p}`));
  if (!ok) throw new Error('bad signature');
  const claims = decode(p);
  if (claims.iss !== `https://${team}`) throw new Error('bad issuer');
  if (![].concat(claims.aud).includes(aud)) throw new Error('bad audience');
  if (!(claims.exp > Date.now() / 1000)) throw new Error('expired');
}

export default {
  async fetch(request, env) {
    const headers = {
      'Access-Control-Allow-Origin': env.INDEX_ORIGIN,
      'Access-Control-Allow-Credentials': 'true',
      'Cache-Control': 'private, no-store',
      Vary: 'Origin',
    };
    try {
      await verify(request.headers.get('Cf-Access-Jwt-Assertion'), env.ACCESS_TEAM_DOMAIN, env.ACCESS_AUD);
    } catch (error) {
      console.warn('rejected:', error.message);
      return Response.json({ error: 'unauthorized' }, { status: 401, headers });
    }

    const { pathname } = new URL(request.url);
    // Visiting /login makes Access run its sign-in; by the time we see the request it has succeeded.
    if (pathname === `${BASE}/login`) {
      return new Response(null, { status: 302, headers: { ...headers, Location: `${env.INDEX_ORIGIN}/` } });
    }
    if (pathname === `${BASE}/hosts.json`) {
      return Response.json({ hosts: JSON.parse(env.PRIVATE_HOSTS) }, { headers });
    }
    return Response.json({ error: 'not found' }, { status: 404, headers });
  },
};
