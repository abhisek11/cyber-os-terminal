"""Tests for merging Chromium and Firefox history in search_browser_history()."""

import datetime
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

import cyber_search

BASE = datetime.datetime(2026, 1, 1, 12, 0)


def chromium_time(when: datetime.datetime) -> int:
    """Microseconds since 1601-01-01 UTC."""
    return int((when.timestamp() + 11644473600) * 1_000_000)


def firefox_time(when: datetime.datetime) -> int:
    """Microseconds since 1970-01-01 UTC."""
    return int(when.timestamp() * 1_000_000)


class BrowserHistoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.chromium = os.path.join(tmp.name, "History")
        self.firefox = os.path.join(tmp.name, "places.sqlite")
        # The copies made by search_browser_history() land here, so leftovers are easy to see.
        self.scratch = os.path.join(tmp.name, "scratch")
        os.mkdir(self.scratch)

        con = sqlite3.connect(self.chromium)
        con.execute("CREATE TABLE urls (url TEXT, title TEXT, visit_count INTEGER, last_visit_time INTEGER)")
        con.executemany(
            "INSERT INTO urls VALUES (?, ?, 1, ?)",
            [(f"https://c{m}.test", f"c{m}", chromium_time(BASE + datetime.timedelta(minutes=m))) for m in (0, 2, 4)],
        )
        con.commit()
        con.close()

        con = sqlite3.connect(self.firefox)
        con.execute("CREATE TABLE moz_places (url TEXT, title TEXT, visit_count INTEGER, last_visit_date INTEGER)")
        con.executemany(
            "INSERT INTO moz_places VALUES (?, ?, 1, ?)",
            [(f"https://f{m}.test", f"f{m}", firefox_time(BASE + datetime.timedelta(minutes=m))) for m in (1, 3, 5)],
        )
        con.commit()
        con.close()

        dbs = [("Chrome", "chromium", self.chromium), ("Firefox", "firefox", self.firefox)]
        for patcher in (
            mock.patch.object(cyber_search, "_discover_browser_dbs", return_value=dbs),
            mock.patch.object(tempfile, "tempdir", self.scratch),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def titles(self, limit: int):
        return [row["title"] for row in cyber_search.search_browser_history("recent", limit=limit)]

    def test_merges_newest_first_across_browsers(self):
        self.assertEqual(self.titles(25), ["f5", "c4", "f3", "c2", "f1", "c0"])

    def test_limit_keeps_the_newest_rows_overall(self):
        self.assertEqual(self.titles(2), ["f5", "c4"])

    def test_finds_rows_that_are_only_in_the_wal_file(self):
        con = sqlite3.connect(self.chromium)
        self.addCleanup(con.close)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA wal_autocheckpoint=0")
        con.execute(
            "INSERT INTO urls VALUES ('https://wal.test', 'wal', 1, ?)",
            (chromium_time(BASE + datetime.timedelta(minutes=9)),),
        )
        con.commit()
        self.assertEqual(self.titles(1), ["wal"])

    def test_leaves_no_temporary_files(self):
        self.titles(25)
        self.assertEqual(os.listdir(self.scratch), [])


if __name__ == "__main__":
    unittest.main()
