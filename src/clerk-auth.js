// Copied from Thebes (src/clerk-auth.js). Sign-in through Clerk. Clerk runs the sign-up and sign-in screens (Google, email codes) and proves who
// someone is; accounts, sessions and everything else stay in D1. No Clerk secret is needed here: the
// session token is checked against the instance's published public keys (JWKS).
let cache = { at: 0, keys: null, url: '' };

/** the Frontend API host is written inside the publishable key: pk_test_<base64 "host$"> */
export function clerkHost(pk) {
  const m = /^pk_(test|live)_(.+)$/.exec(String(pk || ''));
  if (!m) return null;
  try { return atob(m[2].replace(/-/g, '+').replace(/_/g, '/')).replace(/\$$/, '') || null; } catch { return null; }
}

/** the Clerk app to use: production when its key is set, else development (copied from Thebes, minus its domain check) */
export async function clerkKey(env) {
  return env.CLERK_PUBLISHABLE_KEY_LIVE || env.CLERK_PUBLISHABLE_KEY;
}
export const clerkConfig = async (env, origin) => {
  const pk = await clerkKey(env);
  const host = clerkHost(pk);
  return host ? { publishableKey: pk, frontendApi: host } : null;
};

const b64 = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(s.length / 4) * 4, '=')), (ch) => ch.charCodeAt(0));
const json = (s) => JSON.parse(new TextDecoder().decode(b64(s)));

async function keys(env, host) {
  // local tests only: a key of our own instead of Clerk's (never set in production)
  if (env.EMAIL_MODE === 'show' && env.CLERK_TEST_JWK) return [JSON.parse(env.CLERK_TEST_JWK)];
  const url = `https://${host}/.well-known/jwks.json`;
  if (cache.keys && cache.url === url && Date.now() - cache.at < 3600_000) return cache.keys;
  const r = await fetch(url);
  if (!r.ok) throw new Error('could not load Clerk keys (' + r.status + ')');
  cache = { at: Date.now(), keys: (await r.json()).keys, url };
  return cache.keys;
}

/** returns { email, uid, name } or throws with a reason. origins: the addresses the app is allowed to run on */
export async function verifyClerkToken(token, env, origins) {
  const hosts = [env.CLERK_PUBLISHABLE_KEY, env.CLERK_PUBLISHABLE_KEY_LIVE].map(clerkHost).filter(Boolean);
  if (!hosts.length) throw new Error('sign-in is not set up');
  const parts = String(token || '').split('.');
  if (parts.length !== 3) throw new Error('bad token');
  let head, body;
  try { head = json(parts[0]); body = json(parts[1]); } catch { throw new Error('bad token'); }
  if (head.alg !== 'RS256') throw new Error('bad token');
  const host = hosts.find((h) => body.iss === 'https://' + h);
  if (!host) throw new Error('token is from another Clerk app');
  const jwk = (await keys(env, host)).find((k) => k.kid === head.kid);
  if (!jwk) throw new Error('token signed with an unknown key');
  const key = await crypto.subtle.importKey('jwk', { kty: jwk.kty, n: jwk.n, e: jwk.e, alg: 'RS256', ext: true }, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
  if (!(await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64(parts[2]), new TextEncoder().encode(parts[0] + '.' + parts[1])))) throw new Error('bad signature');
  const t = Math.floor(Date.now() / 1000), skew = 10;
  if (!(body.exp > t - skew) || (body.nbf && body.nbf > t + skew)) throw new Error('token expired');
  if (body.azp && !origins.includes(body.azp)) throw new Error('token was made for another site');
  if (!body.sub) throw new Error('bad token');
  const email = String(body.email || '').trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new Error('that account has no email address');
  return { email, uid: body.sub, name: (body.name || '').trim() || null };
}
