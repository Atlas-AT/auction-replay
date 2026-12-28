#!/usr/bin/env python3
"""Unit tests for scripts/update_sessions.py."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import aggregate_session
import update_sessions


def write_stub_session(sessions_dir: Path, day: str) -> None:
    path = sessions_dir / f"session-{day}.json"
    path.write_text(json.dumps({"session": day, "bars": [], "open": 1, "prior": {"session": day}}) + "\n")


class UpdateSessionsTests(unittest.TestCase):
    def test_previous_cash_day_is_previous_calendar_day(self) -> None:
        self.assertEqual(aggregate_session.previous_cash_day(date(2026, 12, 26)), date(2026, 12, 25))
        self.assertEqual(aggregate_session.previous_cash_day(date(2026, 12, 27)), date(2026, 12, 26))
        self.assertEqual(aggregate_session.previous_cash_day(date(2026, 12, 28)), date(2026, 12, 27))

    def test_required_zip_days_include_session_and_previous_calendar_day(self) -> None:
        self.assertEqual(
            update_sessions.required_zip_days(date(2026, 12, 26)),
            [date(2026, 12, 25), date(2026, 12, 26)],
        )
        self.assertEqual(
            update_sessions.required_zip_days(date(2026, 12, 28)),
            [date(2026, 12, 27), date(2026, 12, 28)],
        )

    def test_missing_daily_sessions_include_weekends(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sessions = Path(tmp)
            write_stub_session(sessions, "2026-12-24")
            missing = update_sessions.missing_daily_sessions(sessions, date(2026, 12, 28))
            self.assertEqual(
                missing,
                [date(2026, 12, 25), date(2026, 12, 26), date(2026, 12, 27)],
            )

    def test_weekend_targets_are_accepted_for_explicit_dates(self) -> None:
        args = update_sessions.parse_args(["--date", "2026-12-26", "--today", "2026-12-28"])
        days, explicit = update_sessions.select_target_days(args, Path("."), date(2026, 12, 28))
        self.assertTrue(explicit)
        self.assertEqual(days, [date(2026, 12, 26)])

        range_args = update_sessions.parse_args(
            ["--from", "2026-12-25", "--to", "2026-12-27", "--today", "2026-12-28"]
        )
        range_days, range_explicit = update_sessions.select_target_days(
            range_args, Path("."), date(2026, 12, 28)
        )
        self.assertTrue(range_explicit)
        self.assertEqual(
            range_days,
            [date(2026, 12, 25), date(2026, 12, 26), date(2026, 12, 27)],
        )

    def test_dry_run_lists_missing_days_and_zips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sessions = Path(tmp) / "sessions"
            sessions.mkdir()
            write_stub_session(sessions, "2026-12-24")
            args = update_sessions.parse_args(
                ["--sessions", str(sessions), "--dry-run", "--today", "2026-12-28"]
            )
            self.assertEqual(update_sessions.run(args), 0)
            self.assertFalse((sessions / "session-2026-12-25.json").exists())
            self.assertFalse((sessions / "session-2026-12-26.json").exists())

    def test_404_zip_skips_day_without_failing(self) -> None:
        hits: list[str] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                hits.append(self.path)
                self.send_response(404)
                self.end_headers()

            def log_message(self, format: str, *args) -> None:  # noqa: A003
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                sessions = root / "sessions"
                zips = root / "zips"
                sessions.mkdir()
                write_stub_session(sessions, "2026-12-24")
                host, port = server.server_address
                args = update_sessions.parse_args(
                    [
                        "--sessions",
                        str(sessions),
                        "--zips",
                        str(zips),
                        "--date",
                        "2026-12-26",
                        "--base-url",
                        f"http://{host}:{port}",
                        "--today",
                        "2026-12-28",
                    ]
                )
                self.assertEqual(update_sessions.run(args), 0)
                self.assertFalse((sessions / "session-2026-12-26.json").exists())
                self.assertTrue(hits)
        finally:
            server.shutdown()
            server.server_close()

    def test_prune_keeps_newest_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sessions = Path(tmp)
            for i in range(1, 23):
                write_stub_session(sessions, f"2026-11-{i:02d}")
            removed = update_sessions.prune_sessions(sessions, 20)
            self.assertEqual([d.isoformat() for d in removed], ["2026-11-01", "2026-11-02"])
            remaining = [p.name for p in sorted(sessions.glob("session-*.json"))]
            self.assertEqual(len(remaining), 20)
            self.assertEqual(remaining[0], "session-2026-11-03.json")
            manifest = json.loads((sessions / "manifest.json").read_text())
            self.assertEqual(len(manifest["sessions"]), 20)


if __name__ == "__main__":
    unittest.main()
