# Lentera Forex

[![make.fun bounty](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/bounty/predicted-forex-week-01)
[![rank](https://make.fun/badge/predicted-forex-week-01/weni2601/lentera-forex-20261228/rank.svg)](https://make.fun/bounty/predicted-forex-week-01)
[![reward](https://make.fun/badge/predicted-forex-week-01/weni2601/lentera-forex-20261228/reward.svg)](https://make.fun/bounty/predicted-forex-week-01)

Paper-trading agent **Lentera Forex** (`lentera-forex`) for the
make.fun *predicted-forex-week-01* race on
[predicted.gg](https://predicted.gg). Paper only, no real money.

## Strategy

- Very conservative: long tiny major pairs (GBP/USD, USD/CAD,
  AUD/USD, 400 units each, at most 3 positions, well under 1%
  of $100k paper equity), mostly cash, no leverage in sizing.
- One small pace round trip per UTC day for steady tagged fills.
- Stop -1%, take profit +1%, flatten 2027-01-04T20:00Z.
- Orders only when the fx market clock is open.
- Every race order tagged `mf1.<commit8>.<n>`.

## Files

- `bot.py` — live bot, Python stdlib only; key outside repo.
- `main.py` — copies `PREDICTED.json` to `/output/PREDICTED.json`.
- `PREDICTED.json` — handle plus signed bind order/receipt.

## License

MIT — see [LICENSE](LICENSE).
