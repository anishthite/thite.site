import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../index.js';

const TEAM = 'team.example';
const env = {
  INDEX_ORIGIN: 'https://thite.site', ACCESS_TEAM_DOMAIN: TEAM, ACCESS_AUD: 'aud1',
  PRIVATE_HOSTS: '[{"host":"secret.thite.site","group":"fun"}]',
};
const alg = { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]) };
const pair = await crypto.subtle.generateKey(alg, true, ['sign', 'verify']);
const other = await crypto.subtle.generateKey(alg, true, ['sign', 'verify']);
const jwk = { ...(await crypto.subtle.exportKey('jwk', pair.publicKey)), kid: 'k1' };
globalThis.fetch = async url => {
  assert.equal(url, `https://${TEAM}/cdn-cgi/access/certs`);
  return Response.json({ keys: [jwk] });
};

const enc = v => Buffer.from(JSON.stringify(v)).toString('base64url');
async function token(claims = {}, key = pair.privateKey, header = {}) {
  const body = `${enc({ alg: 'RS256', kid: 'k1', ...header })}.${enc({
    iss: `https://${TEAM}`, aud: ['aud1'], exp: Date.now() / 1000 + 60, ...claims })}`;
  const sig = await crypto.subtle.sign(alg.name, key, new TextEncoder().encode(body));
  return `${body}.${Buffer.from(sig).toString('base64url')}`;
}
const get = (path, jwt, e = env) => worker.fetch(new Request(`https://library.thite.site/api/thite-index${path}`,
  { headers: jwt ? { 'Cf-Access-Jwt-Assertion': jwt } : {} }), e);

test('signed-in visitor gets the list, readable only from the index', async () => {
  const res = await get('/hosts.json', await token());
  assert.equal(res.status, 200);
  assert.equal((await res.json()).hosts[0].host, 'secret.thite.site');
  assert.equal(res.headers.get('Access-Control-Allow-Origin'), 'https://thite.site');
  assert.equal(res.headers.get('Access-Control-Allow-Credentials'), 'true');
  assert.match(res.headers.get('Cache-Control'), /no-store/);
});

test('login returns to the index', async () => {
  const res = await get('/login', await token());
  assert.equal(res.status, 302);
  assert.equal(res.headers.get('Location'), 'https://thite.site/');
});

test('everything else is refused without leaking the list', async () => {
  const bad = {
    missing: undefined,
    garbage: 'a.b.c',
    'wrong key': await token({}, other.privateKey),
    'wrong audience': await token({ aud: ['aud2'] }),
    'wrong issuer': await token({ iss: 'https://evil.example' }),
    expired: await token({ exp: 1 }),
    'no expiry': await token({ exp: undefined }),
    'alg none': await token({}, pair.privateKey, { alg: 'none' }),
  };
  for (const [name, jwt] of Object.entries(bad)) {
    const res = await get('/hosts.json', jwt);
    assert.equal(res.status, 401, name);
    assert.doesNotMatch(await res.text(), /secret/, name);
  }
  assert.equal((await get('/hosts.json', await token(), { ...env, ACCESS_AUD: '' })).status, 401);
});
