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

## Running the site (phase 1–2)

Same stack as Thebes: one Cloudflare Worker (Hono) serves `public/` (site and `/admin.html`) and `/api/*`; data in D1 (`db/migrations/`); sign-in by a 6-digit code emailed through Resend; admins are the emails in `ADMIN_EMAILS`.

Local:
```
npm install
npm run db:local      # creates the local database
npm run dev           # http://localhost:8787 — test mode shows the sign-in code on screen; admin@patternlock.local is admin
```
Load a round (needs `history_plus.pkl` in the model folder, built by `build_recent.py`):
```
INGEST_PIN=local-ingest-pin python3 pipeline/publish.py pipeline/fixtures_2026-12-18.json --model-dir model/football
```
Picks arrive as drafts; publish them in Admin › Publish picks (or pass `--publish`). Published picks are locked.
Make the Golden Slip in Admin › Golden Slip. Settle with `pipeline/settle.py results.json` or Admin › Results queue.

Going live:
1. `npx wrangler d1 create patternlock` → put the id in `wrangler.jsonc`
2. In Resend, add and verify the sending domain; set `EMAIL_FROM`, `ADMIN_EMAILS` and `APP_URL` in `wrangler.jsonc`
3. `npx wrangler secret put RESEND_API_KEY` and `npx wrangler secret put INGEST_PIN` (or add both under the Worker's Settings › Variables and Secrets)
4. `npm run deploy` — runs `scripts/migrate-before-deploy.sh` first, so the live database gets new tables before the code. Connected to GitHub (Workers › Settings › Builds), every push to `main` migrates and deploys; other branches build as previews and never touch the live database.

Premium stays off (`PREMIUM_ENABLED` "0") until the live record has run 8 weeks; plans table rows start inactive.
