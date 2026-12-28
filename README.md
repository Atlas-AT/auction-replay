<p align="center">
  <img src="assets/hero.png" alt="auction-replay: read the auction before it resolves" width="100%">
</p>

<p align="center">
  <a href="https://atlas-at.github.io/auction-replay/"><img src="https://img.shields.io/badge/Live%20Demo-00E5FF?style=flat&logo=googlechrome&logoColor=041016" alt="Live Demo"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/25%20BTC%20Sessions-111827" alt="25 BTC Sessions">
  <img src="https://img.shields.io/badge/Zero%20Install-0F172A" alt="Zero Install">
  <a href="https://x.com/intent/post?text=auction-replay%3A%20read%20the%20auction%20before%20it%20resolves&url=https%3A%2F%2Fatlas-at.github.io%2Fauction-replay%2F&via=traderatlas_"><img src="https://img.shields.io/badge/Share%20on%20X-000000?style=social&logo=x&logoColor=black" alt="Share on X"></a>
</p>

<p align="center"><strong>Read the auction before it resolves.</strong></p>

<p align="center">
  <a href="https://atlas-at.github.io/auction-replay/">Live Demo</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#inside-the-replay">Inside the replay</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#add-a-session">Add a session</a> ·
  <a href="#honest-limits">Honest limits</a>
</p>

# auction-replay

Order-flow education is screenshots and hindsight. **auction-replay** plays a real BTC cash session bar by bar: footprint, developing profile, and CVD build live, then the tape pauses so you call acceptance, rejection, or rotation before the next 30 minutes print.

> Education only. No signals, no P&L, no advice.

**[Launch Live Demo](https://atlas-at.github.io/auction-replay/)**

## Inside the replay

Mid-session footprint with the developing profile, prior-day and overnight levels, volume row, and CVD. Then the drill: a midday call, followed by the 30-minute debrief.

<p align="center">
  <img src="assets/replay-footprint.png" alt="Mid-session auction-replay: footprint bars, developing volume profile with POC, VAH and VAL, prior-day and overnight levels, volume row, and CVD" width="100%">
</p>
<p align="center">
  <img src="assets/replay-debrief.png" alt="auction-replay debrief after a midday call: the next 30 minutes revealed beside the chart, with the score saved locally" width="100%">
</p>

## How it works

<p align="center">
  <img src="assets/how-it-works.png" alt="How auction-replay works: tape builds live, pause and call it, then a 30-minute debrief" width="100%">
</p>

Each cash session is 09:30-16:00 ET, packed into 78 five-minute footprint bars with $10 buckets. As bars print, the developing profile rebuilds from the session so far. POC is the highest-volume price. The value area is the contiguous 70% of volume expanded outward from POC: at each step the algorithm adds the adjacent side with more volume, and a tie expands both sides.

Three pause points land at the open, midday, and the final hour. The question follows the level in play. Buttons match that context: acceptance beyond VAH or VAL, rejection back into value, or rotation to POC. Before the outcome buttons unlock, pick a 1–3 conviction (`1 Low`, `2 Med`, `3 High`) or press `1`, `2`, or `3`. Conviction locks with the call and cannot be changed after the 30-minute reveal. After the call, the next 30 minutes are revealed and scored on what the tape actually did. Call history stays in `localStorage`, including per-tier win rate and sample size `n`. Legacy calls without a conviction still count in the overall score and stay out of the per-tier totals.

## Controls

| Control | What it does |
| --- | --- |
| Footprint cells | Volume-intensity shading, bid × ask prints when bars are wide enough, stacked imbalance outlines |
| Developing profile | POC and contiguous 70% value area update every bar; dashed lines cross the footprint |
| Reference levels | Prior cash-session high, low, POC, VAH, VAL, overnight range, and the session open |
| Sessions | 25 real BTCUSDT cash sessions, plus **Blind random** to hide the date until the close |
| `Space` | Play / pause |
| `Left` / `Right` | Step one bar |
| `1` / `2` / `3` | Set conviction (Low / Med / High) at a pause before calling |
| Jump buttons | Land on the open, midday, or final-hour pause |
| History | Call score, locked conviction, and per-tier win rate with `n` persist in `localStorage` |

<a id="add-a-session"></a>

## Run locally & add a session

Serve the folder and open the page. Sessions load over HTTP.

```bash
python3 -m http.server 8000
```

Then open [http://localhost:8000](http://localhost:8000).

Daily aggTrades zips come from the Binance Vision public archive. Download the session date and the prior cash day, then aggregate:

```bash
# example: fetch one day
curl -O https://data.binance.vision/data/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-2026-12-11.zip

python3 scripts/aggregate_session.py --date 2026-12-11 --zips /path/to/zips --out sessions
python3 scripts/verify_sessions.py sessions
```

`--from` / `--to` with `--weekdays` writes a range and refreshes `sessions/manifest.json`. The replay loads that manifest over HTTP.

## Automated daily refresh

`.github/workflows/update-sessions.yml` runs every day at 08:00 UTC. Crypto trades 24/7, so it finds missing calendar-day sessions (Monday–Sunday, holidays included) after the latest `sessions/session-*.json` date through yesterday UTC, downloads the needed Binance Vision daily zips, runs `scripts/aggregate_session.py`, then `scripts/verify_sessions.py` and `scripts/verify_scoring.py`. If a daily zip is not published yet (HTTP 404), that day is skipped. Session updates are committed to `main` as `Trader Atlas <atlas-at@users.noreply.github.com>`. The library keeps the newest 30 sessions so verification stays inside its 20–30 count. Newly generated sessions use the previous calendar day for prior-day references.

Manual runs: **Actions → Update sessions → Run workflow**. Optional inputs are `date` (`YYYY-MM-DD`) or `date_from` / `date_to` for a backfill.

```bash
python3 scripts/update_sessions.py --dry-run
python3 scripts/test_update_sessions.py
```

GitHub Pages for this repo publishes from `main` (`/`). A push made with the workflow `GITHUB_TOKEN` does not retrigger that branch-based Pages build, so the workflow requests a Pages rebuild after it pushes new sessions.

## Honest limits

<p align="center">
  <img src="assets/limits.png" alt="Honest limits: education only, pre-aggregated replay cells, no DOM or order book" width="100%">
</p>

- **Education only.** No signals, no P&L, no advice. A correct call here proves nothing about live trading.
- **Pre-aggregated replay cells.** Sessions are packed from Binance BTCUSDT aggTrades. This is a replay, not a live tape, and raw trades are not redistributed.
- **No DOM / order book.** There is no free historical tick book. Delta is aggressive flow from the aggTrades maker flag, not intent.

### Data

Aggregated from Binance Vision public daily aggTrades for BTCUSDT. Cash window 09:30-16:00 America/New_York, 5-minute bars, $10 price buckets, buy/sell split by `isBuyerMaker`. Newly generated sessions use the previous calendar day for prior-day references. Overnight range is 16:00 ET to 09:30 ET. Existing committed sessions keep their stored prior metadata.

## License

MIT. Copyright (c) 2026 Trader Atlas. See [LICENSE](LICENSE).

Maintained by [Atlas-AT](https://github.com/Atlas-AT).
