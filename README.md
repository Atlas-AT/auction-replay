![auction-replay: read the auction before it resolves](assets/hero.svg)

![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Order flow](https://img.shields.io/badge/order-flow-D97757)
![Auction theory](https://img.shields.io/badge/auction-theory-6644c1)
![No install](https://img.shields.io/badge/no-install-blue)
[![Share on X](https://img.shields.io/badge/share-on%20X-000000?logo=x)](https://x.com/intent/post?text=auction-replay%3A%20read%20the%20auction%20before%20it%20resolves&url=https://github.com/Atlas-AT/auction-replay)

# auction-replay

**Read the auction before it resolves.** Order-flow education is screenshots and hindsight. auction-replay replays a real BTC cash session bar by bar, footprint, developing profile and CVD building live, and pauses to make you call acceptance or rejection before the tape answers.

## Play

Open `index.html` in a browser. No install, no backend, no keys.

Curated session: Friday Dec 11, 2026, 09:30-16:00 ET, the flush-then-reclaim session. Opening flush to the low, reclaim to the noon high, close mid-range. Binance BTCUSDT spot aggTrades aggregated into 5-minute footprint bars with $10 buckets; venue prices differ slightly from Coinbase spot.

## How it works

- Footprint cells colored by aggressive side, bar outline by close vs open.
- Developing volume profile on the right: POC and 70% value area update every bar, dashed lines across the footprint.
- CVD panel under the footprint, cumulative delta in BTC.
- Replay at 1x, 4x, 16x or 60x, scrub freely.
- Three pause points: opening flush, midday, final hour. Call long bias, short bias or flat; scored against the next 30 minutes. Flat scores when the move stays under 0.15%.

## Honest limits

- Education only. No signals, no P&L, no advice. A correct call here proves nothing about live trading.
- One curated session in v0.1.0. Any-date replay fetched client-side is next; Binance Vision terms are non-commercial, so raw data is never redistributed, only aggregated replay cells for the curated session.
- No order book or DOM: there is no free tick book history.
- Delta sign follows the aggTrades maker flag convention; it is aggressive flow, not intent.

## Data

Aggregated from the Binance Vision public daily aggTrades archive for 2026-12-11, cash window 14:30-21:00 UTC. Aggregation script logic: 5-minute bars, $10 price buckets, buy/sell split by isBuyerMaker.

## License

MIT © 2026 Atlas
