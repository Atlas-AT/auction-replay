#!/usr/bin/env python3
"""Aggregate Binance BTCUSDT aggTrades into auction-replay session JSON.

Usage:
  python3 scripts/aggregate_session.py --date 2026-12-11 --zips /tmp/binance-zips --out sessions
  python3 scripts/aggregate_session.py --from 2026-11-20 --to 2026-12-24 --weekdays --zips /tmp/binance-zips --out sessions

Downloads are not performed here. Fetch daily zips from:
  https://data.binance.vision/data/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-YYYY-MM-DD.zip

Each session covers the cash window 09:30-16:00 America/New_York as 78 five-minute
footprint bars with $10 buckets. Prior-day cash-session H/L/POC/VAH/VAL and the
overnight range (prior 16:00 ET to 09:30 ET) are stored as reference metadata.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
BUCKET = 10
BAR_MINUTES = 5
CASH_BARS = 78


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date", help="Single session date YYYY-MM-DD")
    p.add_argument("--from", dest="date_from", help="Range start YYYY-MM-DD")
    p.add_argument("--to", dest="date_to", help="Range end YYYY-MM-DD")
    p.add_argument("--weekdays", action="store_true", help="Skip Saturday and Sunday")
    p.add_argument("--zips", required=True, help="Directory of BTCUSDT-aggTrades-YYYY-MM-DD.zip files")
    p.add_argument("--out", default="sessions", help="Output directory for session JSON")
    p.add_argument("--manifest", default="sessions/manifest.json", help="Manifest path")
    return p.parse_args()


def cash_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day, 9, 30, tzinfo=ET)
    end = datetime(day.year, day.month, day.day, 16, 0, tzinfo=ET)
    return start, end


def overnight_bounds(day: date) -> tuple[datetime, datetime]:
    prev = day - timedelta(days=1)
    start = datetime(prev.year, prev.month, prev.day, 16, 0, tzinfo=ET)
    end = datetime(day.year, day.month, day.day, 9, 30, tzinfo=ET)
    return start, end


def zip_path(zips: Path, day: date) -> Path:
    return zips / f"BTCUSDT-aggTrades-{day.isoformat()}.zip"


def ts_to_utc(raw: str) -> datetime:
    n = int(raw)
    if n > 10**14:
        seconds = n / 1_000_000
    elif n > 10**11:
        seconds = n / 1_000
    else:
        seconds = float(n)
    return datetime.fromtimestamp(seconds, tz=timezone.utc)


def iter_trades(zips: Path, days: list[date]):
    for day in days:
        path = zip_path(zips, day)
        if not path.exists():
            raise FileNotFoundError(path)
        with zipfile.ZipFile(path) as zf:
            name = zf.namelist()[0]
            with zf.open(name) as raw:
                text = io.TextIOWrapper(raw, encoding="utf-8")
                reader = csv.reader(text)
                for row in reader:
                    if not row or row[0].startswith("agg"):
                        continue
                    price = float(row[1])
                    qty = float(row[2])
                    ts = ts_to_utc(row[5])
                    buyer_maker = row[6].strip().lower() == "true"
                    yield ts, price, qty, buyer_maker


def bucket_price(price: float) -> int:
    return int(price // BUCKET) * BUCKET


def empty_bar(idx: int) -> dict:
    return {
        "t": idx,
        "o": None,
        "h": None,
        "l": None,
        "c": None,
        "vol": 0.0,
        "delta": 0.0,
        "cvd": 0.0,
        "cells": {},
    }


def add_trade(bar: dict, price: float, qty: float, buyer_maker: bool) -> None:
    if bar["o"] is None:
        bar["o"] = price
        bar["h"] = price
        bar["l"] = price
    else:
        bar["h"] = max(bar["h"], price)
        bar["l"] = min(bar["l"], price)
    bar["c"] = price
    bar["vol"] += qty
    buy = 0.0 if buyer_maker else qty
    sell = qty if buyer_maker else 0.0
    bar["delta"] += buy - sell
    key = bucket_price(price)
    cell = bar["cells"].setdefault(key, [0.0, 0.0])
    cell[0] += buy
    cell[1] += sell


def round2(n: float) -> float:
    return round(n + 0.0, 2)


def finalize_bars(bars: list[dict]) -> list[dict]:
    cvd = 0.0
    last_close = None
    out = []
    for bar in bars:
        if bar["o"] is None:
            if last_close is None:
                raise RuntimeError("session opened with no trades")
            bar["o"] = bar["h"] = bar["l"] = bar["c"] = last_close
        last_close = bar["c"]
        cells = []
        vol = 0.0
        delta = 0.0
        for price in sorted(bar["cells"]):
            buy, sell = bar["cells"][price]
            rb, rs = round2(buy), round2(sell)
            cells.append([price, rb, rs])
            vol += rb + rs
            delta += rb - rs
        vol = round2(vol)
        delta = round2(delta)
        cvd = round2(cvd + delta)
        out.append(
            {
                "t": bar["t"],
                "o": round(bar["o"], 1),
                "h": round(bar["h"], 1),
                "l": round(bar["l"], 1),
                "c": round(bar["c"], 1),
                "vol": vol,
                "delta": delta,
                "cvd": cvd,
                "cells": cells,
            }
        )
    return out


def profile_from_bars(bars: list[dict]) -> dict:
    vol: dict[int, float] = {}
    total = 0.0
    high = None
    low = None
    for bar in bars:
        high = bar["h"] if high is None else max(high, bar["h"])
        low = bar["l"] if low is None else min(low, bar["l"])
        for price, buy, sell in bar["cells"]:
            v = buy + sell
            vol[price] = vol.get(price, 0.0) + v
            total += v
    poc = max(vol, key=lambda p: (vol[p], -p))
    vah, val = value_area(vol, total, poc)
    return {
        "high": high,
        "low": low,
        "poc": poc,
        "vah": vah,
        "val": val,
        "volume": round2(total),
    }


def value_area(vol: dict[int, float], total: float, poc: int) -> tuple[int, int]:
    if not vol or total <= 0:
        return poc, poc
    vah = val = poc
    acc = vol.get(poc, 0.0)
    target = total * 0.7
    prices = sorted(vol)
    lo, hi = prices[0], prices[-1]
    while acc < target:
        up = vah + BUCKET
        dn = val - BUCKET
        uv = vol.get(up, 0.0) if up <= hi else None
        dv = vol.get(dn, 0.0) if dn >= lo else None
        if uv is None and dv is None:
            break
        if uv is None:
            val = dn
            acc += dv or 0.0
        elif dv is None:
            vah = up
            acc += uv
        elif uv > dv:
            vah = up
            acc += uv
        elif dv > uv:
            val = dn
            acc += dv
        else:
            vah = up
            acc += uv
            if acc < target:
                val = dn
                acc += dv
    return vah, val


def aggregate_window(zips: Path, start: datetime, end: datetime, bars_n: int | None) -> list[dict] | dict:
    days = []
    cursor = start.astimezone(timezone.utc).date()
    last = (end - timedelta(microseconds=1)).astimezone(timezone.utc).date()
    while cursor <= last:
        days.append(cursor)
        cursor += timedelta(days=1)
    start_utc = start.astimezone(timezone.utc)
    end_utc = end.astimezone(timezone.utc)
    if bars_n is None:
        high = low = None
        vol = 0.0
        for ts, price, qty, _maker in iter_trades(zips, days):
            if ts < start_utc or ts >= end_utc:
                continue
            high = price if high is None else max(high, price)
            low = price if low is None else min(low, price)
            vol += qty
        if high is None:
            raise RuntimeError(f"no trades in {start} .. {end}")
        return {"high": round(high, 1), "low": round(low, 1), "volume": round2(vol)}

    bars = [empty_bar(i) for i in range(bars_n)]
    step = timedelta(minutes=BAR_MINUTES)
    for ts, price, qty, maker in iter_trades(zips, days):
        if ts < start_utc or ts >= end_utc:
            continue
        idx = int((ts - start_utc) / step)
        if 0 <= idx < bars_n:
            add_trade(bars[idx], price, qty, maker)
    return finalize_bars(bars)


def previous_cash_day(day: date) -> date:
    prev = day - timedelta(days=1)
    while prev.weekday() >= 5:
        prev -= timedelta(days=1)
    return prev


def build_session(zips: Path, day: date) -> dict:
    cash_start, cash_end = cash_bounds(day)
    bars = aggregate_window(zips, cash_start, cash_end, CASH_BARS)
    prior_day = previous_cash_day(day)
    prior_start, prior_end = cash_bounds(prior_day)
    prior_bars = aggregate_window(zips, prior_start, prior_end, CASH_BARS)
    prior = profile_from_bars(prior_bars)
    on_start, on_end = overnight_bounds(day)
    overnight = aggregate_window(zips, on_start, on_end, None)
    return {
        "session": day.isoformat(),
        "venue": "Binance BTCUSDT spot aggTrades",
        "window": "09:30-16:00 ET",
        "bar_minutes": BAR_MINUTES,
        "bucket": BUCKET,
        "open": bars[0]["o"],
        "prior": {
            "session": prior_day.isoformat(),
            "high": prior["high"],
            "low": prior["low"],
            "poc": prior["poc"],
            "vah": prior["vah"],
            "val": prior["val"],
        },
        "overnight": overnight,
        "bars": bars,
    }


def daterange(start: date, end: date, weekdays: bool) -> list[date]:
    out = []
    cur = start
    while cur <= end:
        if not weekdays or cur.weekday() < 5:
            out.append(cur)
        cur += timedelta(days=1)
    return out


def write_manifest(out_dir: Path, manifest_path: Path) -> None:
    sessions = []
    for path in sorted(out_dir.glob("session-*.json")):
        data = json.loads(path.read_text())
        sessions.append(
            {
                "id": data["session"],
                "file": path.name,
                "bars": len(data["bars"]),
                "open": data["open"],
                "prior": data["prior"]["session"],
            }
        )
    manifest_path.write_text(json.dumps({"sessions": sessions}, indent=2) + "\n")


def main() -> None:
    args = parse_args()
    zips = Path(args.zips)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.date:
        days = [date.fromisoformat(args.date)]
    elif args.date_from and args.date_to:
        days = daterange(date.fromisoformat(args.date_from), date.fromisoformat(args.date_to), args.weekdays)
    else:
        raise SystemExit("provide --date or --from/--to")
    for day in days:
        print(f"aggregating {day.isoformat()} ...", flush=True)
        session = build_session(zips, day)
        path = out_dir / f"session-{day.isoformat()}.json"
        path.write_text(json.dumps(session, separators=(",", ":")) + "\n")
        print(f"  wrote {path} bars={len(session['bars'])} open={session['open']}")
    write_manifest(out_dir, Path(args.manifest))
    print(f"manifest {args.manifest}")


if __name__ == "__main__":
    main()
