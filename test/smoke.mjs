// Smoke test against a running site:  npm run dev  (then)  npm test        or  BASE=https://your-site npm test
// Read-only on a live site except for one sign-in code request to TEST_EMAIL (off unless TEST_EMAIL is set there).
const BASE = (process.env.BASE || 'http://localhost:8787').replace(/\/$/, '');
let fails = 0;
const ok = (cond, what) => { console.log((cond ? 'ok   ' : 'FAIL ') + what); if (!cond) fails++; };
const j = async (path, init = {}) => { const r = await fetch(BASE + path, { ...init, headers: { 'content-type': 'application/json', ...(init.headers || {}) } }); let body = {}; try { body = await r.json(); } catch {} return { status: r.status, body, headers: r.headers }; };

const home = await fetch(BASE + '/'); ok(home.status === 200 && (await home.text()).includes('<title>Patternlock</title>'), 'site loads');
const admin = await fetch(BASE + '/admin.html'); ok(admin.status === 200, 'admin page loads');
const ins = await j('/api/insights'); ok(ins.status === 200 && Array.isArray(ins.body.insights), `insights list (${ins.body.insights?.length ?? 0} this week)`);
ok(ins.body.cutoffs?.green === 66, 'green cutoff is 66');
const rec = await j('/api/record'); ok(rec.status === 200 && rec.body.all, 'track record');
const sl = await j('/api/slips'); ok(sl.status === 200 && Array.isArray(sl.body.slips), 'golden slips');
ok((await j('/api/admin/overview')).status === 403, 'admin API refuses visitors');
ok((await j('/api/admin/ingest', { method: 'POST', body: '{"events":[]}', headers: { 'x-ingest-pin': 'wrong' } })).status === 403, 'ingest refuses a wrong PIN');
ok((await j('/api/auth/start', { method: 'POST', body: '{"email":"bad"}' })).status === 400, 'sign-in rejects a bad email');
if (process.env.TEST_EMAIL || BASE.includes('localhost')) {
  const email = process.env.TEST_EMAIL || 'smoke@patternlock.local';
  const s = await j('/api/auth/start', { method: 'POST', body: JSON.stringify({ email }) });
  ok(s.status === 200, 'sign-in code sent');
  if (s.body.code) {
    const v = await j('/api/auth/verify', { method: 'POST', body: JSON.stringify({ email, code: s.body.code }) });
    const cookie = (v.headers.get('set-cookie') || '').split(';')[0];
    ok(v.status === 200 && cookie.startsWith('pl='), 'sign-in code accepted');
    const me = await j('/api/me', { headers: { cookie } }); ok(me.body.user?.email === email, 'signed in as ' + email);
  }
}
console.log(fails ? `\n${fails} failed` : '\nall passed');
process.exit(fails ? 1 : 0);
