#!/usr/bin/env python3
"""Download Binance daily aggTrades zips and refresh weekday session JSON.

Usage:
  python3 scripts/update_sessions.py --dry-run
  python3 scripts/update_sessions.py --date 2026-12-25 --zips /tmp/binance-zips
  python3 scripts/update_sessions.py --from 2026-12-25 --to 2026-12-31 --zips /tmp/binance-zips

With no date flags, missing Monday-Friday sessions strictly after the latest
sessions/session-*.json date through yesterday UTC are selected. Daily zips come
from:
  https://data.binance.vision/data/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-YYYY-MM-DD.zip

Each target day needs that day's zip, the previous cash day's zip, and the prior
calendar day's zip so overnight bounds can be aggregated. A 404 means the zip is
not published yet; that day is skipped without failing.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import aggregate_session  # noqa: E402

BASE_URL = "https://data.binance.vision/data/spot/daily/aggTrades/BTCUSDT"
USER_AGENT = "auction-replay-session-refresh"
KEEP_MAX = 30
KEEP_MIN = 20


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date", help="Single session date YYYY-MM-DD")
    p.add_argument("--from", dest="date_from", help="Range start YYYY-MM-DD")
    p.add_argument("--to", dest="date_to", help="Range end YYYY-MM-DD")
    p.add_argument("--sessions", default=str(ROOT / "sessions"), help="Session JSON directory")
    p.add_argument("--zips", help="Directory for downloaded BTCUSDT-aggTrades-YYYY-MM-DD.zip files")
    p.add_argument("--dry-run", action="store_true", help="Print planned dates and zip URLs only")
    p.add_argument("--keep-max", type=int, default=KEEP_MAX, help="Keep at most this many newest sessions")
    p.add_argument("--base-url", default=BASE_URL, help="Binance Vision daily aggTrades base URL")
    p.add_argument("--today", help="Override UTC today YYYY-MM-DD (tests)")
    return p.parse_args(argv)


def utc_today(override: str | None = None) -> date:
    if override:
        return date.fromisoformat(override)
    return datetime.now(timezone.utc).date()


def session_dates(sessions_dir: Path) -> list[date]:
    days = []
    for path in sessions_dir.glob("session-*.json"):
        days.append(date.fromisoformat(path.name[len("session-") : -len(".json")]))
    return sorted(days)


def latest_session_date(sessions_dir: Path) -> date | None:
    days = session_dates(sessions_dir)
    return days[-1] if days else None


def is_weekday(day: date) -> bool:
    return day.weekday() < 5


def daterange(start: date, end: date) -> list[date]:
    out = []
    cur = start
    while cur <= end:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def missing_weekday_sessions(sessions_dir: Path, today: date) -> list[date]:
    yesterday = today - timedelta(days=1)
    latest = latest_session_date(sessions_dir)
    if latest is None:
        start = yesterday
    else:
        start = latest + timedelta(days=1)
    out = []
    for day in daterange(start, yesterday):
        if not is_weekday(day):
            continue
        if (sessions_dir / f"session-{day.isoformat()}.json").exists():
            continue
        out.append(day)
    return out


def explicit_target_days(args: argparse.Namespace) -> list[date] | None:
    if args.date and (args.date_from or args.date_to):
        raise SystemExit("provide --date or --from/--to, not both")
    if args.date:
        return [date.fromisoformat(args.date)]
    if args.date_from or args.date_to:
        if not (args.date_from and args.date_to):
            raise SystemExit("provide both --from and --to")
        start = date.fromisoformat(args.date_from)
        end = date.fromisoformat(args.date_to)
        if end < start:
            raise SystemExit("--to must be on or after --from")
        return daterange(start, end)
    return None


def select_target_days(args: argparse.Namespace, sessions_dir: Path, today: date) -> tuple[list[date], bool]:
    explicit = explicit_target_days(args)
    if explicit is None:
        return missing_weekday_sessions(sessions_dir, today), False
    days = []
    for day in explicit:
        if not is_weekday(day):
            print(f"skip {day.isoformat()}: weekend", flush=True)
            continue
        days.append(day)
    return days, True


def required_zip_days(day: date) -> list[date]:
    needed = {day, day - timedelta(days=1), aggregate_session.previous_cash_day(day)}
    return sorted(needed)


def zip_filename(day: date) -> str:
    return f"BTCUSDT-aggTrades-{day.isoformat()}.zip"


def zip_url(base_url: str, day: date) -> str:
    return f"{base_url.rstrip('/')}/{zip_filename(day)}"


def download_zip(url: str, dest: Path) -> str:
    """Return 'ok', 'missing', or raise on unexpected HTTP/network errors."""
    if dest.exists() and dest.stat().st_size > 0:
        return "ok"
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status = getattr(resp, "status", 200)
            if status == 404:
                return "missing"
            if status != 200:
                raise RuntimeError(f"{url} returned HTTP {status}")
            with tmp.open("wb") as out:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    out.write(chunk)
        tmp.replace(dest)
        return "ok"
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return "missing"
        raise
    finally:
        if tmp.exists():
            tmp.unlink()


def ensure_zips(days: list[date], zips_dir: Path, base_url: str, dry_run: bool) -> dict[date, str]:
    status: dict[date, str] = {}
    for day in days:
        url = zip_url(base_url, day)
        dest = zips_dir / zip_filename(day)
        if dry_run:
            print(f"would fetch {url}", flush=True)
            status[day] = "planned"
            continue
        result = download_zip(url, dest)
        status[day] = result
        if result == "missing":
            print(f"skip zip {day.isoformat()}: not published (404)", flush=True)
        else:
            print(f"ready {dest.name}", flush=True)
    return status


def day_ready(day: date, zip_status: dict[date, str], dry_run: bool) -> bool:
    needed = required_zip_days(day)
    missing = [d for d in needed if zip_status.get(d) == "missing"]
    if missing:
        labels = ", ".join(d.isoformat() for d in missing)
        print(f"skip {day.isoformat()}: missing zip(s) {labels}", flush=True)
        return False
    if dry_run:
        labels = ", ".join(d.isoformat() for d in needed)
        print(f"would aggregate {day.isoformat()} using zips {labels}", flush=True)
    return True


def aggregate_day(day: date, zips_dir: Path, sessions_dir: Path) -> None:
    cmd = [
        sys.executable,
        str(SCRIPTS / "aggregate_session.py"),
        "--date",
        day.isoformat(),
        "--zips",
        str(zips_dir),
        "--out",
        str(sessions_dir),
        "--manifest",
        str(sessions_dir / "manifest.json"),
    ]
    subprocess.run(cmd, check=True)


def prune_sessions(sessions_dir: Path, keep_max: int) -> list[date]:
    days = session_dates(sessions_dir)
    if keep_max < KEEP_MIN:
        raise SystemExit(f"--keep-max must be at least {KEEP_MIN}")
    removed = []
    while len(days) > keep_max:
        oldest = days.pop(0)
        path = sessions_dir / f"session-{oldest.isoformat()}.json"
        path.unlink()
        removed.append(oldest)
        print(f"pruned {path.name} to keep {keep_max} sessions", flush=True)
    if removed:
        aggregate_session.write_manifest(sessions_dir, sessions_dir / "manifest.json")
    return removed


def planned_zip_days(target_days: list[date]) -> list[date]:
    needed: set[date] = set()
    for day in target_days:
        needed.update(required_zip_days(day))
    return sorted(needed)


def run(args: argparse.Namespace) -> int:
    sessions_dir = Path(args.sessions)
    today = utc_today(args.today)
    target_days, explicit = select_target_days(args, sessions_dir, today)
    if not target_days:
        print("no weekday sessions to update", flush=True)
        return 0

    print(
        "targets: " + ", ".join(day.isoformat() for day in target_days),
        flush=True,
    )
    zip_days = planned_zip_days(target_days)
    zips_dir = Path(args.zips) if args.zips else Path("/tmp/binance-zips")
    zip_status = ensure_zips(zip_days, zips_dir, args.base_url, args.dry_run)

    ready = [day for day in target_days if day_ready(day, zip_status, args.dry_run)]
    if args.dry_run:
        if not explicit:
            print("dry-run: scheduled missing-session scan", flush=True)
        return 0
    if not ready:
        print("no session zips published yet", flush=True)
        return 0

    sessions_dir.mkdir(parents=True, exist_ok=True)
    for day in ready:
        aggregate_day(day, zips_dir, sessions_dir)
    prune_sessions(sessions_dir, args.keep_max)
    print(f"updated {len(ready)} session(s)", flush=True)
    return 0


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
