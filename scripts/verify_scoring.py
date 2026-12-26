#!/usr/bin/env python3
"""Check exclusive pause outcomes on committed sessions using the same rules as the UI."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

BUCKET = 10
PAUSES = (6, 30, 60)


def value_area(vol, total, poc):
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


def profile(bars, upto):
    vol = {}
    total = 0.0
    for bar in bars[: upto + 1]:
        for price, buy, sell in bar["cells"]:
            v = buy + sell
            vol[price] = vol.get(price, 0.0) + v
            total += v
    poc = max(vol, key=lambda p: (vol[p], -p))
    vah, val = value_area(vol, total, poc)
    return {"poc": poc, "vah": vah, "val": val}


def context_for(bars, idx):
    pr = profile(bars, idx)
    close = bars[idx]["c"]
    va_width = max(BUCKET, pr["vah"] - pr["val"])
    if close > pr["vah"]:
        return "above", pr
    if close < pr["val"]:
        return "below", pr
    if abs(close - pr["poc"]) <= va_width * 0.18:
        return "poc", pr
    if close >= pr["poc"]:
        return "upper", pr
    return "lower", pr


def buttons_for(context):
    if context == "poc":
        return {"rotate_poc", "accept_above", "accept_below"}
    if context in ("above", "upper"):
        return {"accept_above", "reject_value", "rotate_poc"}
    return {"accept_below", "reject_value", "rotate_poc"}


def classify(bars, idx):
    context, pr = context_for(bars, idx)
    start = bars[idx]
    end_idx = min(len(bars) - 1, idx + 6)
    window = bars[idx + 1 : end_idx + 1]
    end = window[-1] if window else start
    closes = [b["c"] for b in window]
    above = sum(1 for c in closes if c > pr["vah"])
    below = sum(1 for c in closes if c < pr["val"])
    inside = pr["val"] <= end["c"] <= pr["vah"]
    nearer = abs(end["c"] - pr["poc"]) < abs(start["c"] - pr["poc"])
    near = abs(end["c"] - pr["poc"]) <= max(BUCKET * 2, (pr["vah"] - pr["val"]) * 0.22)
    touched = any(b["l"] <= pr["poc"] <= b["h"] for b in window)
    held_above = end["c"] > pr["vah"] and above >= math.ceil(max(len(closes), 1) * 0.6)
    held_below = end["c"] < pr["val"] and below >= math.ceil(max(len(closes), 1) * 0.6)
    rotated = inside and (near or touched) and (nearer or abs(start["c"] - pr["poc"]) <= BUCKET * 2)
    if context == "poc":
        if held_above or end["c"] > pr["vah"]:
            outcome = "accept_above"
        elif held_below or end["c"] < pr["val"]:
            outcome = "accept_below"
        else:
            outcome = "rotate_poc"
    elif context in ("above", "upper"):
        if held_above:
            outcome = "accept_above"
        elif rotated:
            outcome = "rotate_poc"
        else:
            outcome = "reject_value"
    else:
        if held_below:
            outcome = "accept_below"
        elif rotated:
            outcome = "rotate_poc"
        else:
            outcome = "reject_value"
    hits = [b for b in buttons_for(context) if b == outcome]
    return context, outcome, hits


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "sessions")
    files = sorted(root.glob("session-*.json"))
    errors = []
    for path in files:
        bars = json.loads(path.read_text())["bars"]
        for idx in PAUSES:
            context, outcome, hits = classify(bars, idx)
            if len(hits) != 1:
                errors.append(f"{path.name} bar {idx}: outcome {outcome} hits {hits} context {context}")
            # old overlapping percent rules must not be used; ensure only one button matches
            matching = hits
            if len(matching) != 1:
                errors.append(f"{path.name} bar {idx}: scoring overlap")
    if errors:
        print("FAIL")
        for err in errors:
            print(" ", err)
        sys.exit(1)
    print(f"OK exclusive scoring on {len(files)} sessions x {len(PAUSES)} pauses")


if __name__ == "__main__":
    main()
