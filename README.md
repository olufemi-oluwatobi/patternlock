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
