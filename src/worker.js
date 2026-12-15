// Patternlock: one Cloudflare Worker serves the site (public/), the API and the admin console, on the Thebes pattern.
// Sign-in: a 6-digit code sent to the person's email through Resend; users and sessions live in D1. Admins: emails in ADMIN_EMAILS.
// The model pipeline (pipeline/*.py) posts insights and results with the INGEST_PIN secret (header x-ingest-pin).
import { Hono } from 'hono';
import { getCookie, setCookie, deleteCookie } from 'hono/cookie';

const app = new Hono();
const DAY = 86400000;
const now = () => Date.now();
const uid = () => crypto.randomUUID();
const fail = (c, status, error) => c.json({ error }, status);
async function sha(s) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

// ---------- settings and colours ----------
async function settings(env) {
  const rows = (await env.DB.prepare('SELECT key, value FROM settings').all()).results;
  const s = Object.fromEntries(rows.map((r) => [r.key, r.value]));
  return { green: Number(s.cutoff_green ?? 66), red: Number(s.cutoff_red ?? 50), freeGreens: Number(s.free_daily_greens ?? 3) };
}
export const colourOf = (chance, s) => (chance * 100 >= s.green ? 'green' : chance * 100 >= s.red ? 'yellow' : 'red');

// ---------- sessions ----------
app.use('*', async (c, next) => {
  c.set('user', null);
  const sid = getCookie(c, 'pl');
  if (sid) {
    const u = await c.env.DB.prepare(`SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.id_hash = ? AND s.expires_at > ? AND u.is_blocked = 0`)
      .bind(await sha(sid), now()).first();
    if (u) c.set('user', u);
  }
  await next();
});
const user = (c) => c.get('user');
const isAdmin = (c) => user(c)?.role === 'admin';
const admins = (env) => String(env.ADMIN_EMAILS || '').toLowerCase().split(',').map((s) => s.trim()).filter(Boolean);

async function startSession(c, email, name) {
  const env = c.env;
  let u = await env.DB.prepare('SELECT * FROM users WHERE email = ?').bind(email).first();
  const role = admins(env).includes(email) ? 'admin' : 'member';
  if (!u) {
    u = { id: uid(), email, name, role };
    await env.DB.prepare('INSERT INTO users (id, email, name, role, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?)').bind(u.id, email, name, role, now(), now()).run();
  } else {
    await env.DB.prepare('UPDATE users SET role = ?, last_seen_at = ?, name = COALESCE(name, ?) WHERE id = ?').bind(role, now(), name, u.id).run();
  }
  const sid = uid() + uid();
  await env.DB.prepare('INSERT INTO sessions (id_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)').bind(await sha(sid), u.id, now(), now() + 30 * DAY).run();
  setCookie(c, 'pl', sid, { path: '/', httpOnly: true, secure: new URL(c.req.url).protocol === 'https:', sameSite: 'Lax', maxAge: 30 * 86400 });
}

// ---------- sign in with an emailed code ----------
// POST /api/auth/start {email} sends a 6-digit code (EMAIL_MODE "show" returns it instead: local only).
// POST /api/auth/verify {email, code} signs in. A code lasts 10 minutes and dies after 5 wrong tries; 5 codes an hour per email.
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const codeHash = (email, code) => sha(email + '|' + code);
app.post('/api/auth/start', async (c) => {
  const { email } = await c.req.json().catch(() => ({}));
  const e = String(email || '').trim().toLowerCase();
  if (!EMAIL_RE.test(e)) return fail(c, 400, 'that does not look like an email address');
  const recent = await c.env.DB.prepare('SELECT COUNT(*) n FROM login_codes WHERE email = ? AND created_at > ?').bind(e, now() - 3600000).first();
  if (recent.n >= 5) return fail(c, 429, 'too many codes for this email; try again in an hour');
  const n = crypto.getRandomValues(new Uint32Array(1))[0] % 1000000, code = String(n).padStart(6, '0');
  await c.env.DB.prepare('UPDATE login_codes SET used_at = ? WHERE email = ? AND used_at IS NULL').bind(now(), e).run();   // one live code at a time
  await c.env.DB.prepare('INSERT INTO login_codes (id, email, code_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?)').bind(uid(), e, await codeHash(e, code), now(), now() + 10 * 60000).run();
  if (c.env.EMAIL_MODE === 'show') return c.json({ sent: false, code });
  if (!c.env.RESEND_API_KEY) return fail(c, 503, 'email sign-in is not set up yet (RESEND_API_KEY)');
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST', headers: { authorization: `Bearer ${c.env.RESEND_API_KEY}`, 'content-type': 'application/json' },
    body: JSON.stringify({ from: c.env.EMAIL_FROM, to: e, subject: `${code} is your Patternlock code`,
      text: `Your Patternlock sign-in code is ${code}\n\nIt works once, for 10 minutes. If you didn't ask for it, ignore this email.`,
      html: `<div style="font-family:Arial,sans-serif;background:#0e0e0c;color:#f4f4ee;padding:32px;border-radius:16px"><p style="margin:0 0 8px;font-size:18px"><b>pattern<span style="color:#fff23d">lock</span></b></p><p>Your sign-in code:</p><p style="font-size:34px;letter-spacing:8px;font-weight:700;color:#fff23d;margin:8px 0">${code}</p><p style="color:#8a8a82">It works once, for 10 minutes. If you didn't ask for it, ignore this email.</p></div>` }),
  });
  if (!r.ok) { const why = await r.json().catch(() => ({})); console.log('resend error', r.status, JSON.stringify(why)); return fail(c, 502, `the email could not be sent (${r.status})`); }
  return c.json({ sent: true });
});
app.post('/api/auth/verify', async (c) => {
  const { email, code } = await c.req.json().catch(() => ({}));
  const e = String(email || '').trim().toLowerCase(), k = String(code || '').replace(/\D/g, '');
  const row = await c.env.DB.prepare('SELECT * FROM login_codes WHERE email = ? AND used_at IS NULL ORDER BY created_at DESC LIMIT 1').bind(e).first();
  if (!row || row.expires_at < now() || row.attempts >= 5) return fail(c, 400, 'that code has expired; ask for a new one');
  if (row.code_hash !== (await codeHash(e, k))) {
    await c.env.DB.prepare('UPDATE login_codes SET attempts = attempts + 1 WHERE id = ?').bind(row.id).run();
    return fail(c, 400, row.attempts + 1 >= 5 ? 'too many wrong tries; ask for a new code' : 'that code is not right');
  }
  await c.env.DB.prepare('UPDATE login_codes SET used_at = ? WHERE id = ?').bind(now(), row.id).run();
  await startSession(c, e, null);
  return c.json({ ok: true });
});
app.post('/api/auth/signout', async (c) => {
  const sid = getCookie(c, 'pl');
  if (sid) await c.env.DB.prepare('DELETE FROM sessions WHERE id_hash = ?').bind(await sha(sid)).run();
  deleteCookie(c, 'pl', { path: '/' });
  return c.json({ ok: true });
});

async function premium(env, u) {
  if (!u) return false;
  if (u.role === 'admin') return true;
  return !!(await env.DB.prepare("SELECT 1 FROM subscriptions WHERE user_id = ? AND status = 'active' AND ends_at > ?").bind(u.id, now()).first());
}
app.get('/api/me', async (c) => {
  const u = user(c);
  if (!u) return c.json({ user: null });
  return c.json({ user: { id: u.id, email: u.email, name: u.name, role: u.role, premium: await premium(c.env, u) } });
});

// ---------- public: insights ----------
// Premium gating is off until PREMIUM_ENABLED = "1" (plan: after 8 weeks of live record). When on, free visitors see the
// top N green insights per day in full; the rest show as locked cards with no number.
const INSIGHT_SQL = `SELECT i.id, i.chance, i.colour, i.tier, i.published_at, i.before_kickoff, i.source, i.result, i.model_version,
  e.id event_id, e.ext_id, e.title, e.home, e.away, e.competition, e.category, e.starts_at, e.status,
  o.key outcome_key, o.label, r.home_score, r.away_score
  FROM insights i JOIN events e ON e.id = i.event_id JOIN outcomes o ON o.id = i.outcome_id LEFT JOIN results r ON r.event_id = e.id`;

function gate(rows, open, freeGreens) {
  if (open) return rows;
  const byDay = {};
  return rows.map((r) => {
    const d = new Date(r.starts_at).toISOString().slice(0, 10);
    const settled = !!r.result;
    if (settled) return r;                                     // results are always free
    if (r.colour === 'green' && (byDay[d] = (byDay[d] || 0) + 1) <= freeGreens) return r;
    return { ...r, chance: null, colour: null, locked: true };
  });
}

app.get('/api/insights', async (c) => {
  const s = await settings(c.env);
  const from = Number(c.req.query('from')) || now() - DAY / 2, to = Number(c.req.query('to')) || now() + 7 * DAY;
  const colour = c.req.query('colour'), comp = c.req.query('competition');
  let sql = INSIGHT_SQL + ' WHERE i.published_at IS NOT NULL AND e.starts_at BETWEEN ? AND ?';
  const args = [from, to];
  if (colour) { sql += ' AND i.colour = ?'; args.push(colour); }
  if (comp) { sql += ' AND e.competition = ?'; args.push(comp); }
  sql += ' ORDER BY e.starts_at, i.chance DESC';
  const rows = (await c.env.DB.prepare(sql).bind(...args).all()).results;
  const open = c.env.PREMIUM_ENABLED !== '1' || (await premium(c.env, user(c)));
  return c.json({ cutoffs: { green: s.green, red: s.red }, insights: gate(rows.sort((a, b) => b.chance - a.chance).sort((a, b) => a.starts_at - b.starts_at), open, s.freeGreens) });
});

app.get('/api/insights/:id', async (c) => {
  const r = await c.env.DB.prepare(INSIGHT_SQL + ' WHERE i.id = ? AND i.published_at IS NOT NULL').bind(c.req.param('id')).first();
  if (!r) return fail(c, 404, 'not found');
  const s = await settings(c.env);
  const open = c.env.PREMIUM_ENABLED !== '1' || r.result || (await premium(c.env, user(c)));
  const outcomes = (await c.env.DB.prepare('SELECT o.key, o.label, o.chance, o.won FROM outcomes o WHERE o.event_id = ? ORDER BY CASE o.key WHEN \'home\' THEN 0 WHEN \'draw\' THEN 1 ELSE 2 END').bind(r.event_id).all()).results
    .map((o) => ({ ...o, colour: o.chance == null ? null : colourOf(o.chance, s) }));
  const a = await c.env.DB.prepare('SELECT data FROM insight_analysis WHERE insight_id = ?').bind(r.id).first();
  if (!open) return c.json({ insight: { ...r, chance: null, colour: null, locked: true }, outcomes: outcomes.map((o) => ({ key: o.key, label: o.label, locked: true })), analysis: null });
  return c.json({ insight: r, outcomes, analysis: a ? JSON.parse(a.data) : null });
});

// ---------- public: Golden Slip ----------
async function slipLegs(env, id) {
  return (await env.DB.prepare(INSIGHT_SQL + ' JOIN slip_legs l ON l.insight_id = i.id WHERE l.slip_id = ? ORDER BY e.starts_at').bind(id).all()).results;
}
app.get('/api/slips', async (c) => {
  const slips = (await c.env.DB.prepare('SELECT * FROM slips ORDER BY day DESC LIMIT 60').all()).results;
  const open = c.env.PREMIUM_ENABLED !== '1' || (await premium(c.env, user(c)));
  const out = [];
  for (const s of slips) {
    const early = s.status === 'open' && now() < s.first_kickoff && !open;   // premium sees it before the first kick-off
    out.push(early ? { ...s, locked: true, legs: [] } : { ...s, legs: await slipLegs(c.env, s.id) });
  }
  return c.json({ slips: out });
});

// ---------- public: track record (always computed, never typed in) ----------
app.get('/api/record', async (c) => {
  const s = await settings(c.env);
  const rows = (await c.env.DB.prepare(`SELECT i.result, i.source, i.before_kickoff, i.colour, i.chance, e.starts_at, e.category FROM insights i JOIN events e ON e.id = i.event_id
    WHERE i.published_at IS NOT NULL AND i.result IN ('won','lost') AND i.colour = 'green'`).all()).results;
  const weekOf = (t) => { const d = new Date(t); const m = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - ((d.getUTCDay() + 6) % 7))); return m.toISOString().slice(0, 10); };
  const sum = (xs) => ({ n: xs.length, won: xs.filter((r) => r.result === 'won').length });
  const live = rows.filter((r) => r.source === 'live' && r.before_kickoff), back = rows.filter((r) => !(r.source === 'live' && r.before_kickoff));
  const weeks = {};
  for (const r of rows) { const w = weekOf(r.starts_at); (weeks[w] ||= { week: w, n: 0, won: 0, live: 0 }); weeks[w].n++; weeks[w].won += r.result === 'won'; weeks[w].live += r.source === 'live' && r.before_kickoff ? 1 : 0; }
  const slips = (await c.env.DB.prepare("SELECT status, payout_per_100 FROM slips WHERE status IN ('won','lost')").all()).results;
  return c.json({ cutoff: s.green, all: sum(rows), live: sum(live), backfill: sum(back), weeks: Object.values(weeks).sort((a, b) => b.week.localeCompare(a.week)),
    slips: { n: slips.length, won: slips.filter((x) => x.status === 'won').length, staked: slips.length * 100, returned: Math.round(slips.filter((x) => x.status === 'won').reduce((t, x) => t + x.payout_per_100, 0)) } });
});

// ---------- admin and pipeline ----------
// The pipeline sends the INGEST_PIN secret in the x-ingest-pin header; a signed-in admin can do the same from the console.
// Compared in constant time; a wrong PIN gets the same answer as no PIN.
async function pinOk(env, given) {
  if (!env.INGEST_PIN || !given) return false;
  const [a, b] = await Promise.all([sha(String(given)), sha(env.INGEST_PIN)]);
  let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
const needAdmin = async (c, next) => {
  const ok = await pinOk(c.env, c.req.header('x-ingest-pin'));
  if (!ok && !isAdmin(c)) return fail(c, 403, 'admins only');
  c.set('actor', ok ? 'pipeline' : user(c).email);
  await next();
};
app.use('/api/admin/*', needAdmin);

// one model run: upsert events and outcomes, draft (or publish) one insight per event = its most likely outcome.
// An insight that is already published is never changed.
app.post('/api/admin/ingest', async (c) => {
  const b = await c.req.json().catch(() => null);
  if (!b || !Array.isArray(b.events)) return fail(c, 400, 'events needed');
  const s = await settings(c.env), env = c.env, t = now();
  const runId = uid(), category = b.category || 'football', version = String(b.model_version || 'unknown'), publish = !!b.publish, source = b.source === 'backfill' ? 'backfill' : 'live';
  let made = 0, kept = 0, greens = 0;
  for (const ev of b.events) {
    if (!ev.ext_id || !ev.title || !ev.starts_at || !Array.isArray(ev.outcomes) || !ev.outcomes.length) continue;
    let e = await env.DB.prepare('SELECT id FROM events WHERE ext_id = ?').bind(ev.ext_id).first();
    if (!e) { e = { id: uid() }; await env.DB.prepare('INSERT INTO events (id, ext_id, category, competition, title, home, away, starts_at, created_at) VALUES (?,?,?,?,?,?,?,?,?)').bind(e.id, ev.ext_id, category, ev.competition || '', ev.title, ev.home || null, ev.away || null, Number(ev.starts_at), t).run(); }
    const existing = await env.DB.prepare('SELECT id, published_at FROM insights WHERE event_id = ?').bind(e.id).first();
    if (existing?.published_at) { kept++; continue; }
    for (const o of ev.outcomes) {
      await env.DB.prepare('INSERT INTO outcomes (id, event_id, key, label, chance) VALUES (?,?,?,?,?) ON CONFLICT(event_id, key) DO UPDATE SET label = excluded.label, chance = excluded.chance')
        .bind(uid(), e.id, o.key, o.label, Number(o.chance)).run();
    }
    const top = ev.outcomes.filter((o) => o.key !== 'draw').sort((a, b2) => b2.chance - a.chance)[0];
    const out = await env.DB.prepare('SELECT id FROM outcomes WHERE event_id = ? AND key = ?').bind(e.id, top.key).first();
    const colour = colourOf(top.chance, s); greens += colour === 'green';
    const pubAt = publish ? t : null, before = publish ? (t < Number(ev.starts_at) ? 1 : 0) : null;
    if (existing) await env.DB.prepare('DELETE FROM insight_analysis WHERE insight_id = ?').bind(existing.id).run();
    if (existing) await env.DB.prepare('DELETE FROM insights WHERE id = ?').bind(existing.id).run();
    const iid = uid();
    await env.DB.prepare('INSERT INTO insights (id, event_id, outcome_id, chance, colour, model_version, run_id, tier, published_at, before_kickoff, source) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
      .bind(iid, e.id, out.id, Number(top.chance), colour, version, runId, colour === 'green' ? 'free' : 'premium', pubAt, before, source).run();
    if (ev.analysis) await env.DB.prepare('INSERT INTO insight_analysis (insight_id, data) VALUES (?, ?)').bind(iid, JSON.stringify(ev.analysis)).run();
    made++;
  }
  await env.DB.prepare('INSERT INTO model_runs (id, category, model_version, ran_at, games, greens) VALUES (?,?,?,?,?,?)').bind(runId, category, version, t, made, greens).run();
  return c.json({ run: runId, made, kept, greens });
});

app.get('/api/admin/drafts', async (c) => {
  const rows = (await c.env.DB.prepare(INSIGHT_SQL + ' WHERE i.published_at IS NULL ORDER BY e.starts_at, i.chance DESC').all()).results;
  return c.json({ insights: rows });
});
app.post('/api/admin/publish', async (c) => {
  const { ids } = await c.req.json().catch(() => ({}));
  if (!Array.isArray(ids) || !ids.length) return fail(c, 400, 'ids needed');
  let n = 0;
  for (const id of ids) {
    const r = await c.env.DB.prepare('SELECT i.id, e.starts_at FROM insights i JOIN events e ON e.id = i.event_id WHERE i.id = ? AND i.published_at IS NULL').bind(id).first();
    if (!r) continue;
    await c.env.DB.prepare('UPDATE insights SET published_at = ?, before_kickoff = ? WHERE id = ?').bind(now(), now() < r.starts_at ? 1 : 0, id).run();
    n++;
  }
  return c.json({ published: n });
});

// settle one event: store the result, mark each outcome and the insight, then any Golden Slip it sits in
async function settle(env, eventId, res, actor) {
  const ev = await env.DB.prepare('SELECT * FROM events WHERE id = ?').bind(eventId).first();
  let answer = res.answer;
  if (!answer && res.home_score != null) answer = res.home_score > res.away_score ? 'home' : res.home_score < res.away_score ? 'away' : 'draw';
  if (!answer) throw new Error('answer or score needed');
  await env.DB.prepare('INSERT INTO results (event_id, home_score, away_score, answer, source, note, settled_by, settled_at) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(event_id) DO UPDATE SET home_score = excluded.home_score, away_score = excluded.away_score, answer = excluded.answer, source = excluded.source, note = excluded.note, settled_by = excluded.settled_by, settled_at = excluded.settled_at')
    .bind(eventId, res.home_score ?? null, res.away_score ?? null, answer, res.source || 'feed', res.note || null, actor, now()).run();
  await env.DB.prepare('UPDATE outcomes SET won = (key = ?) WHERE event_id = ?').bind(answer, eventId).run();
  await env.DB.prepare("UPDATE events SET status = 'settled' WHERE id = ?").bind(eventId).run();
  await env.DB.prepare("UPDATE insights SET result = CASE WHEN (SELECT key FROM outcomes WHERE id = insights.outcome_id) = ? THEN 'won' ELSE 'lost' END, settled_at = ? WHERE event_id = ?").bind(answer, now(), eventId).run();
  const slips = (await env.DB.prepare("SELECT DISTINCT l.slip_id id FROM slip_legs l JOIN insights i ON i.id = l.insight_id WHERE i.event_id = ?").bind(eventId).all()).results;
  for (const s of slips) {
    const legs = (await env.DB.prepare('SELECT i.result FROM slip_legs l JOIN insights i ON i.id = l.insight_id WHERE l.slip_id = ?').bind(s.id).all()).results;
    const status = legs.some((l) => l.result === 'lost') ? 'lost' : legs.every((l) => l.result === 'won') ? 'won' : 'open';
    await env.DB.prepare('UPDATE slips SET status = ?, settled_at = CASE WHEN ? = \'open\' THEN NULL ELSE ? END WHERE id = ?').bind(status, status, now(), s.id).run();
  }
  return { event: ev.title, answer };
}
app.post('/api/admin/results', async (c) => {
  const b = await c.req.json().catch(() => null);
  const items = Array.isArray(b?.results) ? b.results : b ? [b] : [];
  const done = [], missing = [];
  for (const r of items) {
    const ev = r.event_id ? { id: r.event_id } : await c.env.DB.prepare('SELECT id FROM events WHERE ext_id = ?').bind(r.ext_id || '').first();
    if (!ev) { missing.push(r.ext_id); continue; }
    try { done.push(await settle(c.env, ev.id, r, c.get('actor'))); } catch (e) { missing.push((r.ext_id || r.event_id) + ': ' + e.message); }
  }
  return c.json({ settled: done.length, done, missing });
});
// games that should be over but have no result yet (kick-off more than 3 hours ago)
app.get('/api/admin/queue', async (c) => {
  const rows = (await c.env.DB.prepare(`SELECT e.id, e.ext_id, e.title, e.competition, e.starts_at FROM events e JOIN insights i ON i.event_id = e.id
    WHERE i.published_at IS NOT NULL AND e.status = 'scheduled' AND e.starts_at < ? ORDER BY e.starts_at`).bind(now() - 3 * 3600000).all()).results;
  return c.json({ events: rows });
});

// Golden Slip: the day's published green insights (or the ids given), up to 4 legs, highest chance first
app.post('/api/admin/slips', async (c) => {
  const b = await c.req.json().catch(() => ({}));
  const day = String(b.day || new Date().toISOString().slice(0, 10));
  if (await c.env.DB.prepare('SELECT 1 FROM slips WHERE day = ?').bind(day).first()) return fail(c, 409, 'that day already has a Golden Slip');
  const start = Date.parse(day + 'T00:00:00Z'), end = start + DAY;
  let legs;
  if (Array.isArray(b.insight_ids) && b.insight_ids.length) {
    legs = (await c.env.DB.prepare(`SELECT i.id, i.chance, e.starts_at FROM insights i JOIN events e ON e.id = i.event_id WHERE i.published_at IS NOT NULL AND i.id IN (${b.insight_ids.map(() => '?').join(',')})`).bind(...b.insight_ids).all()).results;
  } else {
    legs = (await c.env.DB.prepare(`SELECT i.id, i.chance, e.starts_at FROM insights i JOIN events e ON e.id = i.event_id WHERE i.published_at IS NOT NULL AND i.colour = 'green' AND e.starts_at BETWEEN ? AND ? AND e.starts_at > ? ORDER BY i.chance DESC LIMIT ?`)
      .bind(start, end, now(), Math.min(Number(b.max_legs) || 4, 6)).all()).results;
  }
  if (legs.length < 2) return fail(c, 400, 'a Golden Slip needs at least 2 green insights that have not kicked off');
  const combined = legs.reduce((p, l) => p * l.chance, 1), id = uid();
  await c.env.DB.prepare('INSERT INTO slips (id, day, combined, payout_per_100, first_kickoff, published_at) VALUES (?,?,?,?,?,?)').bind(id, day, combined, Math.round(10000 / combined) / 100, Math.min(...legs.map((l) => l.starts_at)), now()).run();
  for (const l of legs) await c.env.DB.prepare('INSERT INTO slip_legs (slip_id, insight_id) VALUES (?, ?)').bind(id, l.id).run();
  return c.json({ slip: id, legs: legs.length, combined });
});

app.get('/api/admin/overview', async (c) => {
  const q = (sql, ...a) => c.env.DB.prepare(sql).bind(...a).first();
  return c.json({
    users: (await q('SELECT COUNT(*) n FROM users')).n,
    drafts: (await q('SELECT COUNT(*) n FROM insights WHERE published_at IS NULL')).n,
    published: (await q('SELECT COUNT(*) n FROM insights WHERE published_at IS NOT NULL')).n,
    unsettled: (await q("SELECT COUNT(*) n FROM events e JOIN insights i ON i.event_id = e.id WHERE i.published_at IS NOT NULL AND e.status = 'scheduled' AND e.starts_at < ?", now() - 3 * 3600000)).n,
    runs: (await c.env.DB.prepare('SELECT * FROM model_runs ORDER BY ran_at DESC LIMIT 10').all()).results,
    settings: await settings(c.env),
  });
});
app.get('/api/admin/users', async (c) => c.json({ users: (await c.env.DB.prepare('SELECT id, email, name, role, is_blocked, created_at, last_seen_at FROM users ORDER BY created_at DESC LIMIT 200').all()).results }));
app.post('/api/admin/settings', async (c) => {
  const b = await c.req.json().catch(() => ({}));
  for (const k of ['cutoff_green', 'cutoff_red', 'free_daily_greens']) if (b[k] != null && Number.isFinite(Number(b[k]))) await c.env.DB.prepare('INSERT INTO settings (key, value, updated_by, updated_at) VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_by = excluded.updated_by, updated_at = excluded.updated_at').bind(k, String(Number(b[k])), c.get('actor'), now()).run();
  return c.json({ settings: await settings(c.env) });
});

app.notFound((c) => (c.req.path.startsWith('/api/') ? fail(c, 404, 'not found') : c.env.ASSETS.fetch(new Request(new URL('/index.html', c.req.url)))));
export default app;
