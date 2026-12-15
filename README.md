# Patternlock

Every pick rated. Every result posted.

- `brand/` logo lockup, avatars (dark, lemon), X header, `tokens.css` (colours + font)
- `share-cards/` result cards posted so far
- `site/` website (to be built)
- `model/football` league model (Elo + form, 65% bar, promoted-team fix v2)
- `model/champions_league` cross-league UCL model (v0, small sample)
- `model/tennis` ATP backtest (data licence is non-commercial: do not use for paid picks)
- `ledger/legs.csv` every pick and result. Rows marked "backfill" were worked out after the games.

Large data (match archive, history.pkl) is not committed; `build_recent.py` rebuilds it.

## Running Patternlock

One Cloudflare Worker (Hono) serves the site (`public/`), the admin console (`/admin.html`) and the API (`/api/*`), on the Gorilla Squad (Thebes) setup.
Data lives in D1 (`db/migrations/`). Sign-in is a 6-digit code emailed through Resend. Admins are the emails in `ADMIN_EMAILS`.

### First time

```
npm install
pip install pandas numpy scikit-learn
python3 pipeline/build_model.py          # downloads the match archive, builds the model data (3-10 min)
```

Local test site: `npm run db:local && npm run dev` → http://localhost:8787. The sign-in code shows on screen.
`admin@patternlock.local` is admin. The local PIN is `local-ingest-pin`.

### Deploy to Cloudflare

```
npx wrangler login
npx wrangler d1 create patternlock       # paste the database_id into wrangler.jsonc
npx wrangler secret put RESEND_API_KEY   # resend.com; verify your sending domain there first
npx wrangler secret put INGEST_PIN       # long random string: openssl rand -hex 24
```
In `wrangler.jsonc` set `APP_URL`, `ADMIN_EMAILS` and `EMAIL_FROM`. Then `npm run deploy`.
Every deploy runs `scripts/migrate-before-deploy.sh` first, so the live database gets new tables before the new code.
If the repo is connected under Workers › patternlock › Settings › Builds, every push to `main` migrates and deploys.
Check a deployed site with `BASE=https://your-site npm test`.

### Every round

Set these once in your terminal: `export PATTERNLOCK_API=https://your-site INGEST_PIN=your-pin`

1. **Write the fixtures** in a text file, one game per line (kick-off in UTC):
   `E0 2026-12-19 15:00 MCI HUL`. Team codes: `python3 pipeline/teams.py E0`.
2. **Post the picks:** `python3 pipeline/publish.py fixtures.txt`. They arrive as drafts.
3. **Publish before kick-off:** Admin › Publish picks › Tick green only › Publish ticked. Published picks are locked and marked LIVE.
4. **Golden Slip:** Admin › Golden Slip › pick the day › Make slip.
5. **After the games:** `python3 pipeline/add_results.py "E0 2026-12-19 MCI 3 0 HUL" ... --settle`.
   This adds the scores to the model and settles picks and slips. Games you miss appear in Admin › Results queue.
6. **Update the model:** `python3 pipeline/build_model.py`, so the next round learns from the new results.

Premium stays off (`PREMIUM_ENABLED` "0") until the live record has run 8 weeks.
