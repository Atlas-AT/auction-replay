#!/usr/bin/env python3
"""Verify auction-replay session JSON integrity and contiguous 70% value area."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BUCKET = 10


def value_area(vol: dict[int, float], total: float, poc: int) -> tuple[int, int]:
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


def profile(bars: list[dict], upto: int) -> dict:
    vol: dict[int, float] = {}
    total = 0.0
    for bar in bars[: upto + 1]:
        for price, buy, sell in bar["cells"]:
            v = buy + sell
            vol[price] = vol.get(price, 0.0) + v
            total += v
    poc = max(vol, key=lambda p: (vol[p], -p))
    vah, val = value_area(vol, total, poc)
    included = sum(v for p, v in vol.items() if val <= p <= vah)
    return {"poc": poc, "vah": vah, "val": val, "total": total, "included": included}


def check_session(path: Path) -> list[str]:
    errors = []
    data = json.loads(path.read_text())
    bars = data.get("bars")
    if not isinstance(bars, list) or len(bars) != 78:
        errors.append(f"{path.name}: expected 78 bars")
        return errors
    for key in ("session", "venue", "window", "bar_minutes", "bucket", "open", "prior", "overnight"):
        if key not in data:
            errors.append(f"{path.name}: missing {key}")
    prior = data.get("prior") or {}
    for key in ("session", "high", "low", "poc", "vah", "val"):
        if key not in prior:
            errors.append(f"{path.name}: prior missing {key}")
    overnight = data.get("overnight") or {}
    for key in ("high", "low"):
        if key not in overnight:
            errors.append(f"{path.name}: overnight missing {key}")
    cvd = 0.0
    for i, bar in enumerate(bars):
        if bar.get("t") != i:
            errors.append(f"{path.name}: bar {i} has t={bar.get('t')}")
        for key in ("o", "h", "l", "c", "vol", "delta", "cvd", "cells"):
            if key not in bar:
                errors.append(f"{path.name}: bar {i} missing {key}")
        if bar["h"] < max(bar["o"], bar["c"]) or bar["l"] > min(bar["o"], bar["c"]):
            errors.append(f"{path.name}: bar {i} OHLC inconsistent")
        cell_vol = 0.0
        cell_delta = 0.0
        prev = None
        for cell in bar["cells"]:
            if len(cell) != 3:
                errors.append(f"{path.name}: bar {i} bad cell {cell}")
                continue
            price, buy, sell = cell
            if prev is not None and price != prev + BUCKET:
                errors.append(f"{path.name}: bar {i} buckets not contiguous at {price}")
            prev = price
            if buy < 0 or sell < 0:
                errors.append(f"{path.name}: bar {i} negative cell volume")
            cell_vol += buy + sell
            cell_delta += buy - sell
        if abs(cell_vol - bar["vol"]) > 0.05:
            errors.append(f"{path.name}: bar {i} cell vol {cell_vol:.2f} != {bar['vol']}")
        if abs(cell_delta - bar["delta"]) > 0.05:
            errors.append(f"{path.name}: bar {i} cell delta {cell_delta:.2f} != {bar['delta']}")
        cvd += bar["delta"]
        if abs(cvd - bar["cvd"]) > 0.05:
            errors.append(f"{path.name}: bar {i} cvd {bar['cvd']} != cumulative {cvd:.2f}")
        if bar["cells"]:
            lo_bucket = bar["cells"][0][0]
            hi_bucket = bar["cells"][-1][0]
            if not (lo_bucket <= bar["l"] < lo_bucket + BUCKET or abs(bar["l"] - lo_bucket) < 1e-6):
                if bar["l"] < lo_bucket or bar["l"] >= hi_bucket + BUCKET:
                    errors.append(f"{path.name}: bar {i} low {bar['l']} outside buckets")
            if bar["h"] < lo_bucket or bar["h"] >= hi_bucket + BUCKET + 1e-6:
                errors.append(f"{path.name}: bar {i} high {bar['h']} outside buckets")
    pr = profile(bars, 77)
    if pr["included"] + 1e-9 < pr["total"] * 0.7:
        errors.append(f"{path.name}: close VA covers {pr['included']/pr['total']:.3f} < 0.70")
    if not (pr["val"] <= pr["poc"] <= pr["vah"]):
        errors.append(f"{path.name}: POC outside VA")
    return errors


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "sessions")
    files = sorted(root.glob("session-*.json"))
    if not (20 <= len(files) <= 30):
        print(f"session count {len(files)} outside 20-30")
        sys.exit(1)
    errors = []
    for path in files:
        errors.extend(check_session(path))
    dec11 = root / "session-2026-12-11.json"
    if dec11.exists():
        data = json.loads(dec11.read_text())
        pr = profile(data["bars"], 77)
        print(f"Dec 11 close VA poc={pr['poc']} vah={pr['vah']} val={pr['val']}")
        if pr["vah"] != 47040 or pr["val"] != 46150:
            errors.append(f"Dec 11 close VA expected 47040/46150, got {pr['vah']}/{pr['val']}")
        pr30 = profile(data["bars"], 30)
        pr60 = profile(data["bars"], 60)
        print(f"Dec 11 bar30 VA {pr30['vah']}/{pr30['val']} bar60 VA {pr60['vah']}/{pr60['val']}")
    if errors:
        print("FAIL")
        for err in errors:
            print(" ", err)
        sys.exit(1)
    print(f"OK {len(files)} sessions")


if __name__ == "__main__":
    main()
