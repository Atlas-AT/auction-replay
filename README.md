**Live demo: [https://atlas-at.github.io/auction-replay/](https://atlas-at.github.io/auction-replay/)**

![auction-replay v0.2 footprint replay](assets/replay-v0.2.png)

![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Order flow](https://img.shields.io/badge/order-flow-D97757)
![Auction theory](https://img.shields.io/badge/auction-theory-6644c1)
![No install](https://img.shields.io/badge/no-install-blue)
[![Share on X](https://img.shields.io/badge/share-on%20X-000000?logo=x)](https://x.com/intent/post?text=auction-replay%3A%20read%20the%20auction%20before%20it%20resolves&url=https://atlas-at.github.io/auction-replay/)

# auction-replay

**Read the auction before it resolves.** Order-flow education is screenshots and hindsight. auction-replay replays a real BTC cash session bar by bar, footprint, developing profile and CVD building live, and pauses to make you call acceptance or rejection before the tape answers.

## Play

Open the [live demo](https://atlas-at.github.io/auction-replay/), or serve this folder and open `index.html`. No install, no backend, no keys.

```bash
python3 -m http.server 8000
```

Pick a session, or use **Blind random** to hide the date until the close. Space plays and pauses. Left and Right step one bar. Jump buttons land on the three pause points.

Each cash session is Friday-style US hours: 09:30-16:00 ET. Binance BTCUSDT spot aggTrades are aggregated into 5-minute footprint bars with $10 buckets. Venue prices differ slightly from Coinbase spot.

## How it works

- Footprint cells use volume-intensity shading, bid × ask prints when bars are wide enough, and stacked imbalance outlines.
- Developing volume profile on the right: POC and a contiguous 70% value area expand outward from POC every bar.
- Reference levels: prior cash-session high, low, POC, VAH, VAL, overnight range, and the session open.
- Per-bar volume row, clock labels, and a CVD panel with a zero line.
- Three pause points: opening, midday, final hour. Buttons match the question at the level in play. The call is scored on acceptance beyond VAH/VAL, rejection back into value, or rotation to POC over the next 30 minutes.
- After each call, the next 30 minutes are revealed with a short debrief. Call history stays in `localStorage`.

## Add a session

Daily aggTrades zips come from the Binance Vision public archive. Download the session date and the prior cash day, then aggregate:

```bash
# example: fetch one day
curl -O https://data.binance.vision/data/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-2026-12-11.zip

python3 scripts/aggregate_session.py --date 2026-12-11 --zips /path/to/zips --out sessions
python3 scripts/verify_sessions.py sessions
```

`--from` / `--to` with `--weekdays` writes a range and refreshes `sessions/manifest.json`. The replay loads that manifest over HTTP.

## Honest limits

- Education only. No signals, no P&L, no advice. A correct call here proves nothing about live trading.
- Sessions are pre-aggregated replay cells, not a live tape and not raw trade redistribution.
- No order book or DOM: there is no free tick book history.
- Delta sign follows the aggTrades maker flag convention; it is aggressive flow, not intent.

## Data

Aggregated from Binance Vision public daily aggTrades for BTCUSDT. Cash window 09:30-16:00 America/New_York, 5-minute bars, $10 price buckets, buy/sell split by `isBuyerMaker`. Prior-day references use the previous weekday cash session. Overnight range is 16:00 ET to 09:30 ET.

## License

MIT © 2026 Atlas
